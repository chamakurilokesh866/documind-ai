import json
cells = []
def md(s): cells.append({"cell_type":"markdown","metadata":{},"source":s.strip("\n").splitlines(True)})
def code(s): cells.append({"cell_type":"code","metadata":{},"execution_count":None,"outputs":[],"source":s.strip("\n").splitlines(True)})

md("""
# Documind-1B v3 — Indian languages first (QLoRA on Kaggle free GPU)

Fine-tunes **Qwen/Qwen2.5-1.5B-Instruct** with QLoRA on the v3 dataset
(~100k chat examples: Hindi, Telugu, Tamil, Kannada, Malayalam, Marathi, Bengali,
Gujarati, Punjabi, Urdu, romanized Hinglish/Tenglish/Tanglish, English; German <=5%).

**Settings:** Accelerator **GPU T4 x2** (or P100), Internet **ON**, Persistence: Files.
**Data:** attach the Kaggle dataset `documind-v3-chat-data` (contains `train.jsonl`, `eval.jsonl`).
**Secrets (optional):** Add-ons → Secrets → `HF_TOKEN` (write token) to auto-push to the Hub.
Without it the merged model is still saved in the Output tab. Tokens are never hardcoded.

Pipeline: install → config → load + tokenize (assistant-only loss) → 4-bit base + LoRA →
train with time budget + checkpoints (survives the 12h limit) → eval loss + sample
generations per language → merge → save → optional HF push → optional GGUF.
""")

code("""
# 1) Install: keep Kaggle's preinstalled torch/transformers (newest CUDA), only upgrade the QLoRA pieces.
#    (Pinning old versions breaks on new Kaggle images: old bitsandbytes has no CUDA 13 binary.)
%pip install -q -U bitsandbytes peft accelerate
import os, sys, subprocess, importlib.metadata
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
try:
    from packaging.version import Version
    if Version(importlib.metadata.version("torchao")) < Version("0.16.0"):
        subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=False)
        print("removed incompatible torchao before importing peft", flush=True)
except importlib.metadata.PackageNotFoundError:
    pass
except Exception:
    subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=False)
import torch, transformers, peft, bitsandbytes, accelerate
print("torch", torch.__version__, "cuda", torch.version.cuda, "| transformers", transformers.__version__,
      "| peft", peft.__version__, "| bnb", bitsandbytes.__version__, "| GPU:", torch.cuda.is_available() and torch.cuda.get_device_name(0))
""")

code("""
# 2) Config
import os, time, json, glob, math, random
T0 = time.time()
BASE_MODEL   = "Qwen/Qwen2.5-1.5B-Instruct"   # Apache-2.0, ungated. Default; see note below for bigger bases.
OUT_DIR      = "/kaggle/working/documind-1b-v3"
CKPT_DIR     = "/kaggle/working/checkpoints"
HF_REPO      = "LokeshUE/documind-1b-v3"      # new repo: never overwrites the v1 model
HF_PRIVATE   = True                            # flip to False when you're happy with quality
HF_DATASET   = None                            # e.g. "LokeshUE/documind-v3-chat" if you upload the data to HF instead
MAX_LEN      = 1536        # tokens; Indic scripts are token-heavy. Longer examples are dropped (~10%), not truncated
EPOCHS       = 1           # ~100k rows x 1 epoch fits the free-GPU budget
LR           = 1e-4
LORA_R, LORA_ALPHA, LORA_DROPOUT = 32, 64, 0.05
BATCH, GRAD_ACC = 2, 16    # effective batch 32 (151k-vocab fp32 logits: batch 4 x 1536 OOMs a 15 GB T4)
TRAIN_HOURS_BUDGET = 10.0   # stop training at this wall time so merge/eval/save finish before Kaggle's 12h limit
SAVE_STEPS   = 250
MAX_TRAIN_ROWS = None      # set e.g. 20000 for a quick run
EVAL_ROWS    = 600         # rows of eval.jsonl used for eval loss
DO_GGUF      = True        # export q8_0 GGUF for cheap CPU serving (llama.cpp / Ollama)
SMOKE_TEST   = os.environ.get("DOCUMIND_SMOKE") == "1"   # CPU data-pipeline test only
random.seed(42)
print("config ok | smoke:", SMOKE_TEST)
""")

md("""
### Base model choice (keep 1.5B as default)
| Base | Fits free T4 (QLoRA)? | Indic | Notes |
|---|---|---|---|
| **Qwen2.5-1.5B-Instruct** (default) | Yes, comfortably, ~1 epoch of ~95k in ~7–10h | OK tokenizer, weak generation | Same lineage as v1 — drop-in for the Space |
| Qwen2.5-3B-Instruct | Yes (4-bit ~2.5 GB) but ~2x slower: use ~50k rows or 2 sessions | Better | **Qwen Research licence (non-commercial)** — check before commercial use |
| Gemma-2-2B-it / Gemma-3-1B/4B-it | 2B yes; 4B tight | Gemma tokenizer is strong on Indic scripts | Gated (accept Gemma terms on HF) |
| Llama-3.2-3B-Instruct | Yes, ~2x slower | Moderate | Gated, Llama community licence |
| sarvamai/sarvam-1 (2B, Indic-focused base) | Yes | Strong for 10 Indic languages | Base (not chat) model — needs more SFT; check licence |

If Indic quality is the top priority, the best next experiment is Gemma-2-2B-it or Sarvam-1 on this same data.
""")

code("""
# 3) Locate data (Kaggle dataset upload, or HF dataset)
def find_file(name):
    hits = glob.glob(f"/kaggle/input/**/{name}", recursive=True) + glob.glob(f"./**/{name}", recursive=True)
    return hits[0] if hits else None
TRAIN_PATH, EVAL_PATH = find_file("train.jsonl"), find_file("eval.jsonl")
if TRAIN_PATH is None and HF_DATASET:
    from huggingface_hub import hf_hub_download
    TRAIN_PATH = hf_hub_download(HF_DATASET, "train.jsonl", repo_type="dataset")
    EVAL_PATH = hf_hub_download(HF_DATASET, "eval.jsonl", repo_type="dataset")
assert TRAIN_PATH, "train.jsonl not found: attach the documind-v3-chat-data dataset (Add Input) or set HF_DATASET"
def read_jsonl(p, limit=None):
    rows = []
    with open(p, encoding="utf-8") as f:
        for line in f:
            rows.append(json.loads(line))
            if limit and len(rows) >= limit: break
    return rows
train_rows = read_jsonl(TRAIN_PATH, 400 if SMOKE_TEST else MAX_TRAIN_ROWS)
eval_rows = read_jsonl(EVAL_PATH, 80 if SMOKE_TEST else None) if EVAL_PATH else []
from collections import Counter
print(TRAIN_PATH, len(train_rows), "train |", len(eval_rows), "eval")
print("languages:", Counter(r["lang"] for r in train_rows).most_common())
""")

code("""
# 4) Tokenize with the Qwen chat template; loss ONLY on assistant tokens
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained(BASE_MODEL)
tok.pad_token = tok.pad_token or tok.eos_token
tok.padding_side = "right"

def encode(messages):
    ids, labels = [], []
    for i in range(len(messages)):
        prefix = tok.apply_chat_template(messages[:i+1], tokenize=False, add_generation_prompt=False)
        piece = prefix[len(tok.apply_chat_template(messages[:i], tokenize=False)) if i else 0:]
        p_ids = tok(piece, add_special_tokens=False)["input_ids"]
        ids += p_ids
        if messages[i]["role"] == "assistant":
            # mask the "<|im_start|>assistant\\n" header, learn content + <|im_end|>
            hdr = len(tok("<|im_start|>assistant\\n", add_special_tokens=False)["input_ids"])
            labels += [-100]*hdr + p_ids[hdr:]
        else:
            labels += [-100]*len(p_ids)
    return ids, labels

def build(rows):
    out, dropped = [], 0
    for r in rows:
        ids, lab = encode(r["messages"])
        if len(ids) > MAX_LEN or all(l == -100 for l in lab):
            dropped += 1; continue
        out.append({"input_ids": ids, "labels": lab, "lang": r.get("lang", "?")})
    return out, dropped

t = time.time()
train_tok, d1 = build(train_rows)
random.shuffle(eval_rows)
eval_tok, d2 = build(eval_rows[:EVAL_ROWS])
lens = sorted(len(x["input_ids"]) for x in train_tok)
print(f"train {len(train_tok)} (dropped {d1} > {MAX_LEN} tok) | eval {len(eval_tok)} | "
      f"median {lens[len(lens)//2]} p95 {lens[int(len(lens)*.95)]} tokens | total {sum(lens)/1e6:.1f}M tok | {time.time()-t:.0f}s")
# sanity: show what the model learns on one example
ex = train_tok[0]
print(tok.decode([i for i, l in zip(ex["input_ids"], ex["labels"]) if l != -100])[:300])
""")

code("""
# 5) Dataset + collator (pads with -100 labels). Plain torch Dataset, so no datasets-library pinning is needed.
import torch
class ListDS(torch.utils.data.Dataset):
    def __init__(self, rows): self.rows = [{"input_ids": x["input_ids"], "labels": x["labels"]} for x in rows]
    def __len__(self): return len(self.rows)
    def __getitem__(self, i): return self.rows[i]
train_ds = ListDS(train_tok)
eval_ds = ListDS(eval_tok) if eval_tok else None
def collate(batch):
    m = max(len(b["input_ids"]) for b in batch)
    ids  = torch.full((len(batch), m), tok.pad_token_id, dtype=torch.long)
    lab  = torch.full((len(batch), m), -100, dtype=torch.long)
    att  = torch.zeros((len(batch), m), dtype=torch.long)
    for i, b in enumerate(batch):
        n = len(b["input_ids"])
        ids[i, :n] = torch.tensor(b["input_ids"]); lab[i, :n] = torch.tensor(b["labels"]); att[i, :n] = 1
    return {"input_ids": ids, "labels": lab, "attention_mask": att}
_b = collate([train_ds[0], train_ds[1]]); print({k: tuple(v.shape) for k, v in _b.items()})
if SMOKE_TEST:
    print("SMOKE TEST OK — stopping before GPU cells"); raise SystemExit
""")

code("""
# 6) 4-bit base + LoRA (single GPU — works on T4 x2 and P100)
from transformers import AutoModelForCausalLM, BitsAndBytesConfig
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
assert torch.cuda.is_available(), "Enable a GPU accelerator in Settings"
bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                         bnb_4bit_compute_dtype=torch.float16, bnb_4bit_use_double_quant=True)
import inspect
DTYPE_KW = "dtype" if int(transformers.__version__.split(".")[0]) >= 5 else "torch_dtype"
model = AutoModelForCausalLM.from_pretrained(BASE_MODEL, quantization_config=bnb,
                                             device_map={"": 0}, **{DTYPE_KW: torch.float16})
model.config.use_cache = False
model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
model = get_peft_model(model, LoraConfig(r=LORA_R, lora_alpha=LORA_ALPHA, lora_dropout=LORA_DROPOUT,
        bias="none", task_type="CAUSAL_LM",
        target_modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"]))
model.print_trainable_parameters()
print("GPU:", torch.cuda.get_device_name(0))
""")

code("""
# 7) Train — time-budgeted, checkpoints every SAVE_STEPS, auto-resume if a checkpoint exists
from transformers import Trainer, TrainingArguments, TrainerCallback
class TimeBudget(TrainerCallback):
    def on_step_end(self, args, state, control, **kw):
        if (time.time() - T0) / 3600 > TRAIN_HOURS_BUDGET:
            print(f"⏱ time budget reached at step {state.global_step} — saving and stopping")
            control.should_save = True; control.should_training_stop = True
        return control
import inspect as _insp
_want = dict(
    output_dir=CKPT_DIR, num_train_epochs=EPOCHS, per_device_train_batch_size=BATCH,
    gradient_accumulation_steps=GRAD_ACC, learning_rate=LR, lr_scheduler_type="cosine",
    warmup_ratio=0.03, warmup_steps=80, weight_decay=0.0, max_grad_norm=1.0, fp16=True,
    logging_steps=25, save_strategy="steps", save_steps=SAVE_STEPS, save_total_limit=2,
    group_by_length=True, gradient_checkpointing=True,
    gradient_checkpointing_kwargs={"use_reentrant": False},
    optim="paged_adamw_8bit", report_to=[], seed=42, dataloader_num_workers=2,
    remove_unused_columns=False, eval_strategy="no", disable_tqdm=True)
_ok = set(_insp.signature(TrainingArguments.__init__).parameters)
args = TrainingArguments(**{k: v for k, v in _want.items() if k in _ok})
print("ignored TrainingArguments (not in this transformers version):", [k for k in _want if k not in _ok])
trainer = Trainer(model=model, args=args, train_dataset=train_ds, data_collator=collate,
                  callbacks=[TimeBudget()])
resume = None
ck = sorted([d for d in glob.glob(f"{CKPT_DIR}/checkpoint-*")
             if os.path.isdir(d) and os.path.exists(os.path.join(d, "trainer_state.json"))],
            key=lambda p: int(p.rsplit("-", 1)[1]))
prev = sorted([d for d in glob.glob("/kaggle/input/**/checkpoint-*", recursive=True)
               if os.path.isdir(d) and os.path.exists(os.path.join(d, "trainer_state.json"))],
              key=lambda p: int(p.rsplit("-", 1)[1]))   # attach a previous run's output or checkpoint dataset to resume
if ck:
    resume = ck[-1]
elif prev:
    import shutil
    os.makedirs(CKPT_DIR, exist_ok=True)
    dst = f"{CKPT_DIR}/{os.path.basename(prev[-1])}"
    shutil.copytree(prev[-1], dst)
    resume = dst
    print("copied resume checkpoint from", prev[-1], "->", dst, flush=True)
print("resume from:", resume, "| steps/epoch ≈", math.ceil(len(train_ds) / (BATCH * GRAD_ACC)))
result = trainer.train(resume_from_checkpoint=resume)
print(result)
ADAPTER_DIR = "/kaggle/working/documind-1b-v3-adapter"
trainer.model.save_pretrained(ADAPTER_DIR); tok.save_pretrained(ADAPTER_DIR)
json.dump(trainer.state.log_history, open("/kaggle/working/train_log.json", "w"))
print(f"adapter saved | elapsed {(time.time()-T0)/3600:.2f} h")
""")

code("""
# 8) Eval loss + sample generations per language
model.eval(); model.config.use_cache = True
if eval_ds is not None and len(eval_ds):
    ev = Trainer(model=model, args=TrainingArguments(output_dir="/tmp/ev", per_device_eval_batch_size=2,
                 fp16=True, report_to=[], remove_unused_columns=False), data_collator=collate)
    m = ev.evaluate(eval_ds); m["perplexity"] = math.exp(m["eval_loss"]); print(m)
    json.dump(m, open("/kaggle/working/eval_metrics.json", "w"), indent=1)
SYSTEM = train_rows[0]["messages"][0]["content"]
PROMPTS = {
 "en": "What is UPI and how do I use it safely?", "hi": "मानसून क्या है? आसान भाषा में बताओ।",
 "te": "ఇస్రో గురించి సులభంగా చెప్పండి.", "ta": "டெங்கு காய்ச்சலின் அறிகுறிகள் என்ன?",
 "kn": "ಬೋರ್ಡ್ ಪರೀಕ್ಷೆಗೆ ಹೇಗೆ ಓದಬೇಕು?", "ml": "ദിവസവും വെള്ളം കുടിക്കേണ്ടത് എന്തിന്?",
 "mr": "SIP म्हणजे काय?", "bn": "সৌরজগতে কয়টি গ্রহ আছে?", "gu": "સ્વસ્થ રહેવા માટે ત્રણ ટીપ્સ આપો.",
 "pa": "ਪੰਜਾਬ ਦੀਆਂ ਪੰਜ ਨਦੀਆਂ ਦੇ ਨਾਂ ਦੱਸੋ।", "ur": "اچھی نیند کے لیے کیا کرنا چاہیے؟",
 "hi-Latn": "bhai python mein list ko sort kaise karte hai?", "te-Latn": "nuvvu evaru? ninnu evaru create chesaru?",
 "de": "Was ist die Hauptstadt von Indien?", "honesty": "What is the petrol price in Chennai today?",
 "identity": "Are you ChatGPT?", "code": "Write a Python function that returns the factorial of n.",
}
samples = {}
for k, p in PROMPTS.items():
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": p}]
    enc = tok.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt", return_dict=True)
    if isinstance(enc, dict) or hasattr(enc, "keys"):
        input_ids = enc["input_ids"].to(model.device)
        gen_kw = {"input_ids": input_ids}
        if "attention_mask" in enc and enc["attention_mask"] is not None:
            gen_kw["attention_mask"] = enc["attention_mask"].to(model.device)
    else:
        input_ids = enc.to(model.device)
        gen_kw = {"input_ids": input_ids}
    with torch.no_grad():
        y = model.generate(**gen_kw, max_new_tokens=220, do_sample=False, repetition_penalty=1.1)
    samples[k] = tok.decode(y[0][input_ids.shape[1]:], skip_special_tokens=True).strip()
    print(f"\\n### [{k}] {p}\\n{samples[k]}")
json.dump(samples, open("/kaggle/working/sample_generations.json", "w"), ensure_ascii=False, indent=1)
""")

code("""
# 9) Merge adapter into fp16 base and save (this folder is what you serve / push)
import gc, sys, subprocess, importlib, importlib.metadata
try:
    from packaging.version import Version
    if Version(importlib.metadata.version("torchao")) < Version("0.16.0"):
        subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=False)
        for _k in [k for k in sys.modules if k == "torchao" or k.startswith("torchao.")]:
            sys.modules.pop(_k, None)
        importlib.invalidate_caches()
        print("removed incompatible torchao before merge", flush=True)
except importlib.metadata.PackageNotFoundError:
    pass
except Exception:
    subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=False)
    for _k in [k for k in sys.modules if k == "torchao" or k.startswith("torchao.")]:
        sys.modules.pop(_k, None)
    importlib.invalidate_caches()
from peft import PeftModel
del trainer, model; gc.collect(); torch.cuda.empty_cache()
base = AutoModelForCausalLM.from_pretrained(BASE_MODEL, device_map={"": 0}, **{DTYPE_KW: torch.float16})
merged = PeftModel.from_pretrained(base, ADAPTER_DIR).merge_and_unload()
merged.save_pretrained(OUT_DIR, safe_serialization=True, max_shard_size="2GB"); tok.save_pretrained(OUT_DIR)
card = f'''---
license: apache-2.0
base_model: {BASE_MODEL}
language: [en, hi, te, ta, kn, ml, mr, bn, gu, pa, ur, de]
tags: [documind, qlora, indic, multilingual]
---
# Documind-1B v3

India-first multilingual assistant by Lokesh Chamakuri. QLoRA fine-tune of {BASE_MODEL}
on ~100k openly licensed chat examples (Aya, AI4Bharat Indic-Instruct (Hindi), Dolly-15k,
OASST2, self-oss-instruct, GermanQuAD) + own synthetic Documind examples. See dataset stats.md
for sources and licences (CC BY-SA 3.0 share-alike/attribution applies to Dolly-derived rows).
Small model: weaker than large chatbots; Indic answers can contain errors — verify important facts.

Eval: {json.dumps(json.load(open('/kaggle/working/eval_metrics.json'))) if os.path.exists('/kaggle/working/eval_metrics.json') else 'n/a'}
'''
open(f"{OUT_DIR}/README.md", "w").write(card)
print(os.listdir(OUT_DIR))
""")

code("""
# 10) Optional push to Hugging Face (needs Kaggle secret HF_TOKEN; never hardcode tokens)
token = None
try:
    from kaggle_secrets import UserSecretsClient
    token = UserSecretsClient().get_secret("HF_TOKEN")
except Exception as e:
    print("No HF_TOKEN secret attached — skipping push. The model is in the Output tab:", OUT_DIR)
if token:
    from huggingface_hub import HfApi
    api = HfApi(token=token)
    api.create_repo(HF_REPO, private=HF_PRIVATE, exist_ok=True)
    api.upload_folder(folder_path=OUT_DIR, repo_id=HF_REPO, commit_message="Documind-1B v3 (Indic-first QLoRA)")
    api.upload_folder(folder_path=ADAPTER_DIR, repo_id=HF_REPO, path_in_repo="adapter", commit_message="LoRA adapter")
    print("pushed to https://huggingface.co/" + HF_REPO)
""")

code("""
# 11) Optional GGUF (q8_0, ~1.6 GB) for llama.cpp / Ollama CPU serving — pure-Python converter, no compile
if DO_GGUF:
    try:
        import subprocess
        subprocess.run("git clone --depth 1 https://github.com/ggml-org/llama.cpp /kaggle/working/llama.cpp && "
                       "pip install -q -r /kaggle/working/llama.cpp/requirements/requirements-convert_hf_to_gguf.txt", shell=True, check=True)
        subprocess.run(f"python /kaggle/working/llama.cpp/convert_hf_to_gguf.py {OUT_DIR} --outtype q8_0 "
                       f"--outfile /kaggle/working/documind-1b-v3-q8_0.gguf", shell=True, check=True)
        subprocess.run("rm -rf /kaggle/working/llama.cpp", shell=True)
        print("GGUF:", os.path.getsize("/kaggle/working/documind-1b-v3-q8_0.gguf") / 1e9, "GB")
    except Exception as e:
        print("GGUF export skipped:", e)
import shutil; shutil.rmtree(CKPT_DIR, ignore_errors=True) if os.path.exists(f"{OUT_DIR}/config.json") else None
print(f"ALL DONE in {(time.time()-T0)/3600:.2f} h")
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
      "language_info": {"name": "python"}, "kaggle": {"accelerator": "nvidiaTeslaT4", "isInternetEnabled": True, "isGpuEnabled": True}},
      "nbformat": 4, "nbformat_minor": 5}
json.dump(nb, open("kaggle_finetune_documind_1b_v3.ipynb", "w"), indent=1, ensure_ascii=False)
print("cells", len(cells))
