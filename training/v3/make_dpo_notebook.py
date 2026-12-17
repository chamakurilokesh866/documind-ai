#!/usr/bin/env python3
"""Generate kaggle_dpo/documind_1b_v3_dpo.ipynb + kernel-metadata.json (short TRL DPO pass on Documind-1B v3).

Run AFTER kernel chamakurilokesh/documind-1b-v3-indic-qlora (v3 SFT) has finished: the notebook reads the merged
v3 model from that kernel's output (attached as a kernel source), or from the private HF repo
LokeshUE/documind-1b-v3 when a Kaggle secret HF_TOKEN is attached.
Push with:  .venv/bin/kaggle kernels push -p kaggle_dpo --accelerator NvidiaTeslaT4
"""
import json, os
cells = []
def md(s): cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md("""
# Documind-1B v3 -> v3-DPO (short preference-tuning pass)

Direct Preference Optimization (TRL `DPOTrainer`) with a fresh QLoRA adapter on top of the merged **Documind-1B v3** model.
Teaches the model to prefer: the **same language and script** as the user, **concise** answers, answers that **use the
given document**, and **abstaining** when the document / live data doesn't have the answer.

* Data: Kaggle dataset `chamakurilokesh/documind-v3-dpo-data` -> `dpo_pairs.jsonl` (built from the clean v3 SFT data only).
* Base: output of kernel `chamakurilokesh/documind-1b-v3-indic-qlora` (attached as input), or HF `LokeshUE/documind-1b-v3`
  (needs Kaggle secret `HF_TOKEN`).
* GPU: 1x T4 (fp16). ~4.3k pairs, 1 epoch = ~270 optimizer steps (~1-2 h).
* Output: `/kaggle/working/documind-1b-v3-dpo` (merged fp16) + `documind-1b-v3-dpo-adapter` + metrics/samples.
""")

code("""
# 1) Install: keep Kaggle's torch/transformers, add TRL + QLoRA pieces
%pip install -q -U "trl>=0.19" peft bitsandbytes accelerate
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
import torch, transformers, trl, peft, bitsandbytes
print("torch", torch.__version__, "| transformers", transformers.__version__, "| trl", trl.__version__,
      "| peft", peft.__version__, "| GPU:", torch.cuda.is_available() and torch.cuda.get_device_name(0))
""")

code("""
# 2) Config
import glob, json, random, inspect, time
HF_BASE_REPO = "LokeshUE/documind-1b-v3"        # fallback if the kernel output isn't attached
HF_OUT_REPO  = "LokeshUE/documind-1b-v3-dpo"    # optional push target (private)
OUT_DIR      = "/kaggle/working/documind-1b-v3-dpo"
ADAPTER_DIR  = "/kaggle/working/documind-1b-v3-dpo-adapter"
CKPT_DIR     = "/kaggle/working/dpo_checkpoints"
BETA, LR, EPOCHS = 0.1, 2e-5, 1
BATCH, GRAD_ACC  = 1, 16
MAX_LEN, MAX_PROMPT = 1024, 768
LORA_R, LORA_ALPHA, LORA_DROPOUT = 16, 32, 0.05
SEED = 42
random.seed(SEED); torch.manual_seed(SEED)

def hf_token():
    try:
        from kaggle_secrets import UserSecretsClient
        return UserSecretsClient().get_secret("HF_TOKEN")
    except Exception:
        return os.environ.get("HF_TOKEN")

hits = [os.path.dirname(p) for p in glob.glob("/kaggle/input/**/documind-1b-v3/config.json", recursive=True)]
if hits:
    BASE_MODEL = hits[0]
else:
    tok_ = hf_token()
    assert tok_, "No v3 model found: attach the documind-1b-v3-indic-qlora kernel output or add the HF_TOKEN secret."
    from huggingface_hub import snapshot_download
    BASE_MODEL = snapshot_download(HF_BASE_REPO, token=tok_, local_dir="/kaggle/working/base_v3")
print("base model:", BASE_MODEL)
DATA = (glob.glob("/kaggle/input/**/dpo_pairs.jsonl", recursive=True) + glob.glob("./**/dpo_pairs.jsonl", recursive=True))[0]
print("pairs file:", DATA)
""")

code("""
# 3) Data: conversational preference format {prompt:[system,user], chosen:[assistant], rejected:[assistant]}
from datasets import Dataset
from collections import Counter
rows = [json.loads(l) for l in open(DATA)]
random.shuffle(rows)
n_eval = max(100, int(0.05 * len(rows)))
keep = lambda r: {"prompt": r["prompt"], "chosen": r["chosen"], "rejected": r["rejected"]}
train_ds = Dataset.from_list([keep(r) for r in rows[n_eval:]])
eval_ds  = Dataset.from_list([keep(r) for r in rows[:n_eval]])
print(len(train_ds), "train /", len(eval_ds), "eval pairs |", Counter(r["type"] for r in rows))
""")

code("""
# 4) 4-bit base + LoRA config
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from peft import LoraConfig, prepare_model_for_kbit_training
tok = AutoTokenizer.from_pretrained(BASE_MODEL)
if tok.pad_token is None: tok.pad_token = tok.eos_token
DTYPE_KW = "dtype" if tuple(int(x) for x in transformers.__version__.split(".")[:2]) >= (4, 56) else "torch_dtype"
bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                         bnb_4bit_compute_dtype=torch.float16)
model = AutoModelForCausalLM.from_pretrained(BASE_MODEL, quantization_config=bnb, device_map={"": 0},
                                             **{DTYPE_KW: torch.float16})
model.config.use_cache = False
model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
lora = LoraConfig(r=LORA_R, lora_alpha=LORA_ALPHA, lora_dropout=LORA_DROPOUT, bias="none", task_type="CAUSAL_LM",
                  target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
""")

code("""
# 5) DPO trainer (kwargs filtered against the installed TRL version)
from trl import DPOConfig, DPOTrainer
want = dict(output_dir=CKPT_DIR, beta=BETA, learning_rate=LR, num_train_epochs=EPOCHS,
            per_device_train_batch_size=BATCH, per_device_eval_batch_size=BATCH, gradient_accumulation_steps=GRAD_ACC,
            max_length=MAX_LEN, max_prompt_length=MAX_PROMPT, truncation_mode="keep_end",
            lr_scheduler_type="cosine", warmup_ratio=0.05, logging_steps=10, save_steps=50, save_total_limit=2,
            eval_strategy="steps", evaluation_strategy="steps", eval_steps=50, fp16=True, bf16=False,
            gradient_checkpointing=True, gradient_checkpointing_kwargs={"use_reentrant": False},
            loss_type="sigmoid", report_to=[], remove_unused_columns=False, seed=SEED, optim="paged_adamw_8bit")
params = inspect.signature(DPOConfig.__init__).parameters
cfg = DPOConfig(**{k: v for k, v in want.items() if k in params})
print("ignored (not in this TRL):", [k for k in want if k not in params])
tkw = {"processing_class": tok} if "processing_class" in inspect.signature(DPOTrainer.__init__).parameters else {"tokenizer": tok}
trainer = DPOTrainer(model=model, ref_model=None, args=cfg, train_dataset=train_ds, eval_dataset=eval_ds,
                     peft_config=lora, **tkw)
trainer.model.print_trainable_parameters()
""")

code("""
# 6) Train (resumes from the last checkpoint if this notebook is re-run with its own output attached)
prev = sorted(glob.glob(f"{CKPT_DIR}/checkpoint-*") + glob.glob("/kaggle/input/**/dpo_checkpoints/checkpoint-*", recursive=True),
              key=lambda p: int(p.rsplit("-", 1)[-1]))
t0 = time.time()
res = trainer.train(resume_from_checkpoint=prev[-1] if prev else None)
print("train done in %.1f min" % ((time.time() - t0) / 60), res.metrics)
ev = trainer.evaluate()
print(ev)
json.dump({"train": res.metrics, "eval": ev, "log": trainer.state.log_history},
          open("/kaggle/working/dpo_metrics.json", "w"), indent=1)
trainer.model.save_pretrained(ADAPTER_DIR); tok.save_pretrained(ADAPTER_DIR)
""")

code("""
# 7) Quick style probes (DPO model with adapter on)
SYSTEM = rows[0]["prompt"][0]["content"]
PROBES = {"te": "భారతదేశ రాజధాని ఏది?", "hi": "भारत की राजधानी क्या है?", "te-Latn": "UPI ante enti? chinna ga cheppu",
          "hi-Latn": "exam ke liye kaise padhu? 5 din bache hain", "ta": "தண்ணீர் ஏன் முக்கியம்?",
          "en": "Explain what an API is in two sentences.",
          "rag_abstain": "Use only the context below to answer. If the answer is not in the context, say that you don't know.\\n\\nContext:\\nThe college canteen opens at 9 AM.\\n\\nQuestion: Who runs the canteen?",
          "live": "What is the petrol price in Chennai today?"}
model = trainer.model; model.eval(); model.config.use_cache = True
samples = {}
for k, p in PROBES.items():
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
        y = model.generate(**gen_kw, max_new_tokens=160, do_sample=False, repetition_penalty=1.1)
    samples[k] = tok.decode(y[0][input_ids.shape[1]:], skip_special_tokens=True).strip()
    print(f"\\n### [{k}] {p}\\n{samples[k]}")
json.dump(samples, open("/kaggle/working/dpo_sample_generations.json", "w"), ensure_ascii=False, indent=1)
""")

code("""
# 8) Merge adapter into the fp16 v3 base and save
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
m = json.load(open("/kaggle/working/dpo_metrics.json"))["eval"]
card = "---\\nlicense: apache-2.0\\nbase_model: LokeshUE/documind-1b-v3\\ntags: [dpo, trl, documind, indic]\\n---\\n"
card += "# Documind-1B v3-DPO\\n\\nDocumind-1B v3 (Qwen2.5-1.5B-Instruct lineage, Indic-first SFT) + a short DPO pass "
card += f"(beta={BETA}, LoRA r={LORA_R}, 1 epoch) on ~4.3k preference pairs built from the clean v3 data: same language/script, "
card += "concise, use the document, abstain when unsure.\\n\\nEval (held-out pairs): "
card += json.dumps({k: round(v, 4) for k, v in m.items() if isinstance(v, (int, float))}) + "\\n"
open(f"{OUT_DIR}/README.md", "w").write(card)
print(os.listdir(OUT_DIR))
""")

code("""
# 9) Optional: push to Hugging Face (needs Kaggle secret HF_TOKEN; never hard-code tokens)
token = hf_token()
if token:
    from huggingface_hub import HfApi
    api = HfApi(token=token)
    api.create_repo(HF_OUT_REPO, private=True, exist_ok=True)
    api.upload_folder(folder_path=OUT_DIR, repo_id=HF_OUT_REPO, commit_message="Documind-1B v3-DPO")
    for f in ["dpo_metrics.json", "dpo_sample_generations.json"]:
        api.upload_file(path_or_fileobj=f"/kaggle/working/{f}", path_in_repo=f, repo_id=HF_OUT_REPO)
    print("pushed https://huggingface.co/" + HF_OUT_REPO)
else:
    print("No HF_TOKEN secret - skipping push. Output tab has", OUT_DIR, "(push from the box with push_dpo_to_hf.sh)")
import shutil
if os.path.exists(f"{OUT_DIR}/config.json"): shutil.rmtree(CKPT_DIR, ignore_errors=True)
shutil.rmtree("/kaggle/working/base_v3", ignore_errors=True)
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
      "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
os.makedirs("kaggle_dpo", exist_ok=True)
json.dump(nb, open("kaggle_dpo/documind_1b_v3_dpo.ipynb", "w"), indent=1, ensure_ascii=False)
json.dump({"id": "chamakurilokesh/documind-1b-v3-dpo", "title": "documind-1b-v3-dpo", "code_file": "documind_1b_v3_dpo.ipynb",
           "language": "python", "kernel_type": "notebook", "is_private": True, "enable_gpu": True, "enable_internet": True,
           "dataset_sources": ["chamakurilokesh/documind-v3-dpo-data"], "competition_sources": [],
           "kernel_sources": ["chamakurilokesh/documind-1b-v3-indic-qlora"], "model_sources": []},
          open("kaggle_dpo/kernel-metadata.json", "w"), indent=1)
print("wrote kaggle_dpo/")
