#!/usr/bin/env python3
"""Merge teacher outputs into train_v3_2.jsonl + SFT-only distill set + DPO pairs.
Usage: python3 distill/merge_teacher.py [--download] [--out-dir DIR] [--in-dir DIR]
  --download pulls the Kaggle kernel output (chamakurilokesh/documind-teacher-distill) into distill/teacher_out_dl first.
Outputs (out_data/ by default):
  sft_teacher_v1.jsonl   accepted teacher answers as Documind chat rows (Documind system prompt)
  train_v3_2.jsonl       train_v3_1 with noisy refs (aya_collection_mt, romanized:*) replaced by teacher answers,
                         plus new teacher rows (lang-switch prompts); eval/bench prompts removed
  dpo_pairs_v3_2.jsonl   teacher (chosen) vs current model (rejected), then existing dpo_pairs.jsonl
  distill_summary.json
"""
import json, os, sys, glob, subprocess, collections, random, argparse
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H)
sys.path.insert(0, H)
from quality import check, norm_text
random.seed(7)
ap = argparse.ArgumentParser()
ap.add_argument("--download", action="store_true")
ap.add_argument("--in-dir", default=os.path.join(H, "teacher_out_dl"))
ap.add_argument("--out-dir", default=os.path.join(ROOT, "out_data"))
a = ap.parse_args()
DATA = os.path.join(ROOT, "out_data")
if a.download:
    os.makedirs(a.in_dir, exist_ok=True)
    env = dict(os.environ, KAGGLE_API_TOKEN=os.environ.get("KAGGLE_KEY", ""), KAGGLE_USERNAME="ChamakuriLokesh")
    subprocess.run([os.path.join(ROOT, ".venv/bin/kaggle"), "kernels", "output",
                    "chamakurilokesh/documind-teacher-distill", "-p", a.in_dir], env=env, check=True)
prompts = {}
for l in open(os.path.join(H, "kaggle_teacher_dataset", "prompts.jsonl"), encoding="utf-8"):
    p = json.loads(l); prompts[p["id"]] = p
sysmsg = open(os.path.join(H, "kaggle_teacher_dataset", "documind_system_prompt.txt"), encoding="utf-8").read()
def last_user(msgs): return [m for m in msgs if m["role"] == "user"][-1]["content"]

teacher, student = {}, {}
files = sorted(f for f in glob.glob(os.path.join(a.in_dir, "**", "*.jsonl"), recursive=True))
assert files, "no teacher output found in " + a.in_dir
why = collections.Counter()
for fn in files:
    for l in open(fn, encoding="utf-8"):
        try: r = json.loads(l)
        except Exception: continue
        p = prompts.get(r.get("id"))
        if not p: continue
        ok, w = check(r["answer"], p["lang"], finish_reason=r.get("finish"))   # re-check locally
        if r["role"] == "student":
            student[r["id"]] = (r["answer"], ok, w)
        else:
            why[(r["model"].split("/")[-1], w)] += 1
            if ok and r["id"] not in teacher:
                teacher[r["id"]] = (r["answer"], r["model"])

held = set()
for l in open(os.path.join(DATA, "eval.jsonl"), encoding="utf-8"):
    held.add(norm_text(last_user(json.loads(l)["messages"])))
for l in open(os.path.join(ROOT, "bench", "bench.jsonl"), encoding="utf-8"):
    held.add(norm_text(json.loads(l)["user"]))

sft = []
for pid, (ans, model) in teacher.items():
    p = prompts[pid]
    if norm_text(last_user(p["messages"])) in held: continue
    sft.append({"messages": [{"role": "system", "content": sysmsg}] + p["messages"] + [{"role": "assistant", "content": ans}],
                "lang": p["lang"], "source": "distill:" + model.split("/")[-1], "kind": p.get("kind") or p["task"],
                "orig_source": p["orig_source"], "pid": pid})
os.makedirs(a.out_dir, exist_ok=True)
with open(os.path.join(a.out_dir, "sft_teacher_v1.jsonl"), "w", encoding="utf-8") as f:
    for r in sft: f.write(json.dumps(r, ensure_ascii=False) + "\n")

by_prompt = {norm_text(last_user(r["messages"])): r for r in sft}
used = set(); replaced = 0; dropped_held = 0; out = []
for l in open(os.path.join(DATA, "train_v3_1.jsonl"), encoding="utf-8"):
    r = json.loads(l)
    u = [m for m in r["messages"] if m["role"] == "user"]
    key = norm_text(u[-1]["content"]) if u else None
    if key in held:
        dropped_held += 1; continue
    t = by_prompt.get(key)
    if t and str(r.get("source", "")).startswith(("aya_collection_mt", "romanized:")) and key not in used:
        r = dict(r, messages=r["messages"][:-1] + [t["messages"][-1]], source=r["source"] + "+" + t["source"])
        replaced += 1; used.add(key)
    out.append(r)
added = 0
for key, t in by_prompt.items():
    if key not in used and t["orig_source"] == "documind-langswitch-synth":
        out.append({k: t[k] for k in ("messages", "lang", "source", "kind")}); added += 1
random.shuffle(out)
with open(os.path.join(a.out_dir, "train_v3_2.jsonl"), "w", encoding="utf-8") as f:
    for r in out: f.write(json.dumps(r, ensure_ascii=False) + "\n")

pairs = []
for r in sft:
    s = student.get(r["pid"])
    if not s or norm_text(s[0]) == norm_text(r["messages"][-1]["content"]): continue
    pairs.append({"prompt": r["messages"][:-1], "chosen": [r["messages"][-1]],
                  "rejected": [{"role": "assistant", "content": s[0]}],
                  "type": "teacher_vs_student" + ("" if s[1] else ":" + s[2]), "lang": r["lang"], "source": r["source"]})
pairs.sort(key=lambda p: ":" not in p["type"])   # student-failed pairs first
existing = [json.loads(l) for l in open(os.path.join(DATA, "dpo_pairs.jsonl"), encoding="utf-8")]
with open(os.path.join(a.out_dir, "dpo_pairs_v3_2.jsonl"), "w", encoding="utf-8") as f:
    for r in pairs + existing: f.write(json.dumps(r, ensure_ascii=False) + "\n")
summary = {"teacher_files": [os.path.relpath(x, a.in_dir) for x in files], "teacher_accepted": len(teacher),
           "sft_rows": len(sft), "train_v3_2_rows": len(out), "replaced_noisy_refs": replaced,
           "dropped_eval_bench_dups": dropped_held, "added_langswitch": added, "student_answers": len(student),
           "dpo_new_pairs": len(pairs), "dpo_student_failed": sum(1 for p in pairs if ":" in p["type"]),
           "dpo_total": len(pairs) + len(existing),
           "filter": {f"{m}:{w}": n for (m, w), n in why.most_common()},
           "sft_by_lang": dict(collections.Counter(r["lang"] for r in sft))}
json.dump(summary, open(os.path.join(a.out_dir, "distill_summary.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps(summary, indent=1, ensure_ascii=False))
