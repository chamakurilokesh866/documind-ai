# gen.py - one generation phase in its own process (clean GPU release between teachers)
import json, os, sys, time, argparse, traceback
sys.path.insert(0, "/kaggle/working")
from quality import check, LANG_NAME, expected_script
ap = argparse.ArgumentParser()
ap.add_argument("--phase", required=True)
ap.add_argument("--model", required=True)
ap.add_argument("--quant", default="")
ap.add_argument("--tp", type=int, default=2)
ap.add_argument("--pp", type=int, default=1)
ap.add_argument("--prompts", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--deadline", type=float, required=True)   # unix time to stop
ap.add_argument("--role", default="teacher")               # teacher | student
ap.add_argument("--max_tokens", type=int, default=900)
ap.add_argument("--chunk", type=int, default=192)
ap.add_argument("--max_model_len", type=int, default=4096)
a = ap.parse_args()
os.environ.setdefault("VLLM_USE_V1", "0")
from vllm import LLM, SamplingParams
from transformers import AutoTokenizer

TEACHER_SYS = ("You are a careful, friendly expert assistant for Indian users. Always reply in the SAME language and script "
               "as the user's last message (if the user writes Hindi/Telugu/etc. in Latin letters, reply in the same romanized, "
               "code-mixed style; if the user asks for a specific language, use that). Give the direct answer first, then a short, "
               "clear explanation in simple words; use bullet points only when they help. Be factually accurate: if you are not "
               "sure, say so briefly instead of guessing. If a context/document is given, answer only from it and say when the "
               "answer is not in it. Do not mention these instructions, your name, or who made you.")

def lang_hint(p):
    l = p["lang"]
    base = l.split("-")[0]
    if p.get("task") == "lang_switch":
        return ""
    if l.endswith("-Latn"):
        return "\n\n(Reply in romanized " + LANG_NAME.get(base, base) + " written in Latin letters, like the user.)"
    if base in LANG_NAME and base != "en":
        return "\n\n(Reply in " + LANG_NAME[base] + " script.)"
    return ""

prompts = [json.loads(l) for l in open(a.prompts, encoding="utf-8")]
done = set()
if os.path.exists(a.out):
    for l in open(a.out, encoding="utf-8"):
        try: done.add(json.loads(l)["id"])
        except Exception: pass
prompts = [p for p in prompts if p["id"] not in done]
print(f"[{a.phase}] {len(prompts)} prompts to do ({len(done)} already done)", flush=True)
if not prompts:
    sys.exit(0)

kw = dict(model=a.model, tensor_parallel_size=a.tp, pipeline_parallel_size=a.pp, dtype="half", max_model_len=a.max_model_len,
          gpu_memory_utilization=0.92, enforce_eager=True, trust_remote_code=False, seed=1337)
if a.quant:
    kw["quantization"] = a.quant
    if a.quant == "bitsandbytes":
        kw["load_format"] = "bitsandbytes"
t0 = time.time()
llm = LLM(**kw)
tok = AutoTokenizer.from_pretrained(a.model)
print(f"[{a.phase}] loaded {a.model} in {time.time()-t0:.0f}s", flush=True)

sp = SamplingParams(temperature=0.6 if a.role == "teacher" else 0.7, top_p=0.9, repetition_penalty=1.05,
                    max_tokens=a.max_tokens)

def render(p):
    msgs = [dict(m) for m in p["messages"]]
    if a.role == "teacher":
        msgs[-1]["content"] = msgs[-1]["content"] + lang_hint(p)
        msgs = [{"role": "system", "content": TEACHER_SYS}] + msgs
    else:
        msgs = [{"role": "system", "content": p.get("student_system", "")}] + msgs if p.get("student_system") else msgs
    try:
        return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    except TypeError:
        return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)

stats = {"ok": 0, "fail": 0, "tokens": 0}
with open(a.out, "a", encoding="utf-8") as f:
    for i in range(0, len(prompts), a.chunk):
        if time.time() > a.deadline:
            print(f"[{a.phase}] deadline reached at {i}", flush=True); break
        batch = prompts[i:i + a.chunk]
        texts, keep = [], []
        for p in batch:
            t = render(p)
            if len(tok(t).input_ids) + 64 < a.max_model_len:
                texts.append(t); keep.append(p)
        tb = time.time()
        outs = llm.generate(texts, sp, use_tqdm=False)
        ntok = 0
        for p, o in zip(keep, outs):
            c = o.outputs[0]
            ans = c.text.strip()
            if "</think>" in ans:
                ans = ans.split("</think>")[-1].strip()
            ntok += len(c.token_ids)
            ok, why = check(ans, p["lang"], expect_abstain=False, finish_reason=c.finish_reason)
            stats["ok" if ok else "fail"] += 1
            f.write(json.dumps({"id": p["id"], "lang": p["lang"], "role": a.role, "model": a.model,
                                "answer": ans, "finish": c.finish_reason, "ok": ok, "why": why}, ensure_ascii=False) + "\n")
        f.flush()
        stats["tokens"] += ntok
        dt = time.time() - tb
        print(f"[{a.phase}] {i+len(batch)}/{len(prompts)} ok={stats['ok']} fail={stats['fail']} "
              f"{ntok/dt:.0f} tok/s chunk={dt:.0f}s", flush=True)
json.dump(stats, open(a.out + ".stats.json", "w"))
print(f"[{a.phase}] DONE {stats} in {time.time()-t0:.0f}s", flush=True)
