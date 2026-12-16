import json
cells = []
def md(s): cells.append({"cell_type":"markdown","metadata":{},"source":s.strip("\n").splitlines(True)})
def code(s): cells.append({"cell_type":"code","metadata":{},"execution_count":None,"outputs":[],"source":s.strip("\n").splitlines(True)})

md("""
# CodeMind-1B — Documind AI's coding model (QLoRA on a Kaggle T4)

Fine-tunes **Qwen/Qwen2.5-Coder-1.5B-Instruct** (Apache-2.0) with QLoRA on ~48k commercially clean
coding + data science chat rows (Python-heavy, JS/TS, SQL, pandas/NumPy/scikit-learn, Indic code explanations,
RAG over code context, CodeMind identity). Data: Kaggle dataset **codemind-1b-data** (train.jsonl, eval.jsonl, manifest.json).
Outputs in /kaggle/working: codemind-1b-adapter/ (LoRA), codemind-1b/ (merged fp16), train_log.json,
eval_metrics.json, humaneval_smoke.json, sample_generations.json. Time-budgeted to finish in ~8h.
""")

code("""
# 1) Packages: use Kaggle's preinstalled torch/transformers/bitsandbytes (pip-upgrading bnb broke on CUDA 13).
import os, importlib, subprocess, sys
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
for pkg in ["peft", "bitsandbytes", "accelerate"]:
    try: importlib.import_module(pkg)
    except Exception:
        print("installing", pkg); subprocess.run([sys.executable, "-m", "pip", "install", "-q", pkg], check=False)
import torch, transformers, peft, bitsandbytes, accelerate
print("torch", torch.__version__, "cuda", torch.version.cuda, "| transformers", transformers.__version__,
      "| peft", peft.__version__, "| bnb", bitsandbytes.__version__, "| GPU:", torch.cuda.is_available() and torch.cuda.get_device_name(0))
""")

code("""
# 2) Config
import time, json, glob, math, random, re
T0 = time.time()
BASE_MODEL   = "Qwen/Qwen2.5-Coder-1.5B-Instruct"   # Apache-2.0, ungated
NAME         = "codemind-1b"
OUT_DIR      = f"/kaggle/working/{NAME}"
ADAPTER_DIR  = f"/kaggle/working/{NAME}-adapter"
CKPT_DIR     = "/kaggle/working/checkpoints"
MAX_LEN      = 1536       # longer rows (~0.1%) are dropped, not truncated
EPOCHS       = 1
LR           = 1.5e-4
LORA_R, LORA_ALPHA, LORA_DROPOUT = 32, 64, 0.05
BATCH, GRAD_ACC = 2, 16   # effective 32; proven not to OOM a 15 GB T4 at 1536 tokens
TRAIN_HOURS_BUDGET = 6.5  # training stops here; merge + evals + save need ~1h -> whole run <= ~8h
SAVE_STEPS   = 200
EVAL_ROWS    = 500
HUMANEVAL_N  = 40         # small HumanEval subset for a pass@1 smoke eval (greedy)
SMOKE_TEST   = os.environ.get("CODEMIND_SMOKE") == "1"
random.seed(42)
print("config ok | smoke:", SMOKE_TEST)
""")

code("""
# 3) Data
def find_file(name):
    hits = glob.glob(f"/kaggle/input/**/{name}", recursive=True) + glob.glob(f"./**/{name}", recursive=True)
    return hits[0] if hits else None
TRAIN_PATH, EVAL_PATH = find_file("train.jsonl"), find_file("eval.jsonl")
assert TRAIN_PATH, "train.jsonl not found: attach the codemind-1b-data dataset"
def read_jsonl(p, limit=None):
    rows = []
    with open(p, encoding="utf-8") as f:
        for line in f:
            rows.append(json.loads(line))
            if limit and len(rows) >= limit: break
    return rows
train_rows = read_jsonl(TRAIN_PATH, 300 if SMOKE_TEST else None)
eval_rows = read_jsonl(EVAL_PATH, 60 if SMOKE_TEST else None) if EVAL_PATH else []
from collections import Counter
print(TRAIN_PATH, len(train_rows), "train |", len(eval_rows), "eval")
print("sources:", Counter(r["source"] for r in train_rows).most_common())
print("code langs:", Counter(r["code_lang"] for r in train_rows).most_common(8))
""")

code("""
# 4) Tokenize with the Qwen chat template; loss only on assistant tokens
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained(BASE_MODEL)
tok.pad_token = tok.pad_token or tok.eos_token
tok.padding_side = "right"
HDR = len(tok("<|im_start|>assistant\\n", add_special_tokens=False)["input_ids"])
def encode(messages):
    ids, labels = [], []
    for i in range(len(messages)):
        prefix = tok.apply_chat_template(messages[:i+1], tokenize=False, add_generation_prompt=False)
        piece = prefix[len(tok.apply_chat_template(messages[:i], tokenize=False)) if i else 0:]
        p_ids = tok(piece, add_special_tokens=False)["input_ids"]
        ids += p_ids
        labels += ([-100]*HDR + p_ids[HDR:]) if messages[i]["role"] == "assistant" else [-100]*len(p_ids)
    return ids, labels
def build(rows):
    out, dropped = [], 0
    for r in rows:
        ids, lab = encode(r["messages"])
        if len(ids) > MAX_LEN or all(l == -100 for l in lab): dropped += 1; continue
        out.append({"input_ids": ids, "labels": lab})
    return out, dropped
t = time.time()
train_tok, d1 = build(train_rows)
random.shuffle(eval_rows)
eval_tok, d2 = build(eval_rows[:EVAL_ROWS])
lens = sorted(len(x["input_ids"]) for x in train_tok)
TOTAL_TOK = sum(lens)
print(f"train {len(train_tok)} (dropped {d1}) | eval {len(eval_tok)} | median {lens[len(lens)//2]} p95 {lens[int(len(lens)*.95)]} | "
      f"total {TOTAL_TOK/1e6:.1f}M tok | {time.time()-t:.0f}s")
""")

code("""
# 5) Dataset + collator
class ListDS(torch.utils.data.Dataset):
    def __init__(self, rows): self.rows = rows
    def __len__(self): return len(self.rows)
    def __getitem__(self, i): return self.rows[i]
train_ds, eval_ds = ListDS(train_tok), (ListDS(eval_tok) if eval_tok else None)
def collate(batch):
    m = max(len(b["input_ids"]) for b in batch)
    ids = torch.full((len(batch), m), tok.pad_token_id, dtype=torch.long)
    lab = torch.full((len(batch), m), -100, dtype=torch.long)
    att = torch.zeros((len(batch), m), dtype=torch.long)
    for i, b in enumerate(batch):
        n = len(b["input_ids"])
        ids[i, :n] = torch.tensor(b["input_ids"]); lab[i, :n] = torch.tensor(b["labels"]); att[i, :n] = 1
    return {"input_ids": ids, "labels": lab, "attention_mask": att}
print({k: tuple(v.shape) for k, v in collate([train_ds[0], train_ds[1]]).items()})
if SMOKE_TEST:
    print("SMOKE TEST OK — stopping before GPU cells"); raise SystemExit
""")

code("""
# 6) 4-bit base + LoRA
from transformers import AutoModelForCausalLM, BitsAndBytesConfig
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
assert torch.cuda.is_available(), "Enable a GPU accelerator"
bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                         bnb_4bit_compute_dtype=torch.float16, bnb_4bit_use_double_quant=True)
DTYPE_KW = "dtype" if int(transformers.__version__.split(".")[0]) >= 5 else "torch_dtype"
model = AutoModelForCausalLM.from_pretrained(BASE_MODEL, quantization_config=bnb, device_map={"": 0}, **{DTYPE_KW: torch.float16})
model.config.use_cache = False
model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
model = get_peft_model(model, LoraConfig(r=LORA_R, lora_alpha=LORA_ALPHA, lora_dropout=LORA_DROPOUT, bias="none",
        task_type="CAUSAL_LM", target_modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"]))
model.print_trainable_parameters()
""")

code("""
# 7) Train — time-budgeted, checkpointed, prints throughput + ETA
from transformers import Trainer, TrainingArguments, TrainerCallback
class Budget(TrainerCallback):
    def on_train_begin(self, args, state, control, **kw): self.t = time.time()
    def on_log(self, args, state, control, logs=None, **kw):
        if state.global_step and "loss" in (logs or {}):
            el = time.time() - self.t; rate = state.global_step / el
            eta = (state.max_steps - state.global_step) / rate / 3600
            print(f"step {state.global_step}/{state.max_steps} loss {logs['loss']:.4f} | {rate*3600:.0f} steps/h | ETA {eta:.2f} h | wall {(time.time()-T0)/3600:.2f} h", flush=True)
    def on_step_end(self, args, state, control, **kw):
        if (time.time() - T0) / 3600 > TRAIN_HOURS_BUDGET:
            print(f"time budget reached at step {state.global_step} — saving and stopping", flush=True)
            control.should_save = True; control.should_training_stop = True
        return control
import inspect as _insp
_want = dict(output_dir=CKPT_DIR, num_train_epochs=EPOCHS, per_device_train_batch_size=BATCH,
    gradient_accumulation_steps=GRAD_ACC, learning_rate=LR, lr_scheduler_type="cosine", warmup_steps=60,
    weight_decay=0.0, max_grad_norm=1.0, fp16=True, logging_steps=10, save_strategy="steps", save_steps=SAVE_STEPS,
    save_total_limit=2, group_by_length=True, gradient_checkpointing=True, gradient_checkpointing_kwargs={"use_reentrant": False},
    optim="paged_adamw_8bit", report_to=[], seed=42, dataloader_num_workers=2, remove_unused_columns=False,
    eval_strategy="no", disable_tqdm=True)
_ok = set(_insp.signature(TrainingArguments.__init__).parameters)
args = TrainingArguments(**{k: v for k, v in _want.items() if k in _ok})
print("ignored args:", [k for k in _want if k not in _ok])
trainer = Trainer(model=model, args=args, train_dataset=train_ds, data_collator=collate, callbacks=[Budget()])
# Resume: if a previous version's output is attached (kernel source), copy its latest checkpoint so training
# continues from there instead of starting over.
import shutil
if not glob.glob(f"{CKPT_DIR}/checkpoint-*"):
    _prev = [d for d in glob.glob("/kaggle/input/**/checkpoint-*", recursive=True)
             if os.path.exists(os.path.join(d, "trainer_state.json")) and "codemind" in d]
    if _prev:
        _prev.sort(key=lambda d: int(d.rsplit("-", 1)[1]))
        os.makedirs(CKPT_DIR, exist_ok=True)
        shutil.copytree(_prev[-1], os.path.join(CKPT_DIR, os.path.basename(_prev[-1])))
        print("resuming from previous run's", _prev[-1], flush=True)
ck = sorted(glob.glob(f"{CKPT_DIR}/checkpoint-*"), key=lambda p: int(p.rsplit("-", 1)[1]))
print("steps/epoch ≈", math.ceil(len(train_ds) / (BATCH * GRAD_ACC)), "| resume:", ck[-1] if ck else None, flush=True)
result = trainer.train(resume_from_checkpoint=ck[-1] if ck else None)
print(result)
trainer.model.save_pretrained(ADAPTER_DIR); tok.save_pretrained(ADAPTER_DIR)
json.dump(trainer.state.log_history, open("/kaggle/working/train_log.json", "w"))
print(f"adapter saved | elapsed {(time.time()-T0)/3600:.2f} h", flush=True)
""")

code("""
# 8) Eval loss on held-out rows
model.eval()
metrics = {}
if eval_ds is not None and len(eval_ds):
    ev = Trainer(model=model, args=TrainingArguments(output_dir="/tmp/ev", per_device_eval_batch_size=2, fp16=True,
                 report_to=[], remove_unused_columns=False), data_collator=collate)
    metrics = ev.evaluate(eval_ds); metrics["perplexity"] = math.exp(metrics["eval_loss"]); print(metrics)
metrics["train_steps"] = trainer.state.global_step; metrics["train_hours"] = (time.time()-T0)/3600
""")

code("""
# 9) Merge adapter into fp16 base and save
import gc
# Kaggle's image ships torchao 0.10, and peft >= 0.21 raises ImportError in PeftModel.from_pretrained when
# torchao is older than 0.16. torchao is not used here, so remove it before merging.
import importlib.util
if importlib.util.find_spec("torchao") is not None:
    try:
        from packaging.version import Version
        import torchao
        _old = Version(torchao.__version__) < Version("0.16.0")
    except Exception:
        _old = True
    if _old:
        subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=False)
        print("removed incompatible torchao before merge", flush=True)
from peft import PeftModel
del trainer, model; gc.collect(); torch.cuda.empty_cache()
base = AutoModelForCausalLM.from_pretrained(BASE_MODEL, device_map={"": 0}, **{DTYPE_KW: torch.float16})
merged = PeftModel.from_pretrained(base, ADAPTER_DIR).merge_and_unload()
merged.save_pretrained(OUT_DIR, safe_serialization=True, max_shard_size="2GB"); tok.save_pretrained(OUT_DIR)
shutil_ok = os.path.exists(f"{OUT_DIR}/config.json"); print("merged saved:", shutil_ok, os.listdir(OUT_DIR), flush=True)
""")

code("""
# 10) HumanEval smoke eval (pass@1, greedy, small subset) for CodeMind-1B, then the base model if time allows
from huggingface_hub import hf_hub_download
import pandas as pd, tempfile
he = pd.read_parquet(hf_hub_download("openai/openai_humaneval", "openai_humaneval/test-00000-of-00001.parquet", repo_type="dataset"))
he = he.iloc[::max(1, len(he)//HUMANEVAL_N)].head(HUMANEVAL_N)
SYSTEM = train_rows[0]["messages"][0]["content"]
def gen(m, msgs, n=512):
    x = tok.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt").to(m.device)
    with torch.no_grad(): y = m.generate(x, max_new_tokens=n, do_sample=False, pad_token_id=tok.pad_token_id)
    return tok.decode(y[0][x.shape[1]:], skip_special_tokens=True)
def extract(text, prompt):
    blocks = re.findall(r"\x60\x60\x60(?:python|py)?\\n(.*?)\x60\x60\x60", text, re.S)
    code = max(blocks, key=len) if blocks else text
    return code if "def " in code else prompt + code
def run_case(code, test, entry):
    prog = code + "\\n\\n" + test + f"\\n\\ncheck({entry})\\n"
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f: f.write(prog)
    try: return subprocess.run([sys.executable, f.name], capture_output=True, timeout=10).returncode == 0
    except subprocess.TimeoutExpired: return False
def humaneval(m, label):
    m.eval(); ok = 0; t = time.time()
    for _, r in he.iterrows():
        msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content":
                "Complete this Python function. Return the full function in a python code block.\\n\\n\x60\x60\x60python\\n" + r.prompt + "\x60\x60\x60"}]
        code = extract(gen(m, msgs), r.prompt)
        if not re.search(r"^(from|import) ", code, re.M): code = "\\n".join(l for l in r.prompt.splitlines() if l.startswith(("from ", "import "))) + "\\n" + code
        ok += run_case(code, r.test, r.entry_point)
    res = {"model": label, "n": len(he), "pass@1": ok / len(he), "seconds": round(time.time() - t)}
    print(res, flush=True); return res
smoke = {"codemind-1b": humaneval(merged, "codemind-1b")}
PROMPTS = {
 "identity": "Who are you?", "py": "Write a Python function that checks if a string is a palindrome, with tests.",
 "pandas": "I have a DataFrame df with columns city and amount. Show total amount per city, sorted descending.",
 "sql": "Write SQL to get the top 5 customers by total order value from customers(id, name) and orders(id, customer_id, total).",
 "ts": "Write a TypeScript function that debounces another function.",
 "te": "ఈ code ని explain చేయండి:\\n\x60\x60\x60python\\nnums = [3, 1, 2]\\nprint(sorted(nums, reverse=True))\\n\x60\x60\x60",
 "hi-Latn": "bhai python mein dictionary ko value se sort kaise karte hai?",
}
samples = {k: gen(merged, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": p}], 300) for k, p in PROMPTS.items()}
for k, v in samples.items(): print(f"\\n### [{k}]\\n{v[:600]}")
json.dump(samples, open("/kaggle/working/sample_generations.json", "w"), ensure_ascii=False, indent=1)
del merged, base; gc.collect(); torch.cuda.empty_cache()
if (time.time() - T0) / 3600 < 10.5:
    bm = AutoModelForCausalLM.from_pretrained(BASE_MODEL, device_map={"": 0}, **{DTYPE_KW: torch.float16})
    smoke["base:" + BASE_MODEL] = humaneval(bm, BASE_MODEL); del bm
json.dump(smoke, open("/kaggle/working/humaneval_smoke.json", "w"), indent=1)
metrics["humaneval_smoke"] = smoke
json.dump(metrics, open("/kaggle/working/eval_metrics.json", "w"), indent=1)
""")

code("""
# 11) Clean up checkpoints (keep adapter + merged) and finish
import shutil
if os.path.exists(f"{OUT_DIR}/config.json"): shutil.rmtree(CKPT_DIR, ignore_errors=True)
print(f"ALL DONE in {(time.time()-T0)/3600:.2f} h")
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
      "language_info": {"name": "python"}, "kaggle": {"accelerator": "nvidiaTeslaT4", "isInternetEnabled": True, "isGpuEnabled": True}},
      "nbformat": 4, "nbformat_minor": 5}
json.dump(nb, open("kaggle_kernel/codemind_1b_qlora.ipynb", "w"), indent=1, ensure_ascii=False)
print("cells", len(cells))
