#!/usr/bin/env python3
"""Turn a Hugging Face checkpoint into a plain fp16 model folder that llama.cpp can convert.

Handles three cases:
  * plain fp16/bf16/fp32 model         -> copied as is
  * bitsandbytes 4-bit (nf4/fp4) model -> dequantized to fp16 (exactly what the served model computes with)
  * PEFT LoRA adapter (adapter_config) -> merged into its base model
Usage: prepare_fp16.py <src_dir> <out_dir> [--base BASE_REPO]
"""
import argparse, json, os, shutil, sys
import torch
from safetensors import safe_open
from safetensors.torch import save_file

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("out"); ap.add_argument("--base", default=None)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
COPY = ["tokenizer.json", "tokenizer_config.json", "chat_template.jinja", "generation_config.json",
        "special_tokens_map.json", "vocab.json", "merges.txt", "added_tokens.json"]

def copy_aux(src):
    for f in COPY:
        if os.path.exists(os.path.join(src, f)):
            shutil.copy(os.path.join(src, f), os.path.join(a.out, f))
    # transformers>=5 writes extra_special_tokens as a list, which older tokenizer loaders
    # (incl. llama.cpp's converter) choke on; normalise it and inline the chat template.
    tc = os.path.join(a.out, "tokenizer_config.json")
    if os.path.exists(tc):
        t = json.load(open(tc))
        if isinstance(t.get("extra_special_tokens"), list):
            t["additional_special_tokens"] = t.pop("extra_special_tokens")
        for k in ("backend", "is_local", "local_files_only"):
            t.pop(k, None)
        ct = os.path.join(a.out, "chat_template.jinja")
        if "chat_template" not in t and os.path.exists(ct):
            t["chat_template"] = open(ct).read()
        json.dump(t, open(tc, "w"), indent=2, ensure_ascii=False)

if os.path.exists(os.path.join(a.src, "adapter_config.json")):
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import PeftModel
    base = a.base or json.load(open(os.path.join(a.src, "adapter_config.json")))["base_model_name_or_path"]
    print("merging LoRA adapter into", base)
    m = AutoModelForCausalLM.from_pretrained(base, torch_dtype=torch.float16)
    m = PeftModel.from_pretrained(m, a.src).merge_and_unload()
    m.save_pretrained(a.out, safe_serialization=True)
    AutoTokenizer.from_pretrained(a.src if os.path.exists(os.path.join(a.src, "tokenizer.json")) else base).save_pretrained(a.out)
    copy_aux(a.src); sys.exit(0)

cfg = json.load(open(os.path.join(a.src, "config.json")))
qc = cfg.get("quantization_config") or {}
files = sorted(f for f in os.listdir(a.src) if f.endswith(".safetensors"))
if qc.get("quant_method") != "bitsandbytes" or not qc.get("load_in_4bit", qc.get("_load_in_4bit")):
    print("not a bnb-4bit checkpoint: copying as is")
    for f in os.listdir(a.src):
        p = os.path.join(a.src, f)
        if os.path.isfile(p): shutil.copy(p, os.path.join(a.out, f))
    copy_aux(a.src); sys.exit(0)

from bitsandbytes.functional import QuantState, dequantize_4bit
tensors = {}
for f in files:
    with safe_open(os.path.join(a.src, f), framework="pt") as sf:
        raw = {k: sf.get_tensor(k) for k in sf.keys()}
    bases = sorted({k.split(".weight.")[0] + ".weight" for k in raw if ".weight.quant_state." in k})
    used = set()
    for b in bases:
        comps = {k[len(b) + 1:]: v for k, v in raw.items() if k.startswith(b + ".")}
        used.update(b + "." + c for c in comps); used.add(b)
        qs = QuantState.from_dict(comps, device=torch.device("cpu"))
        w = dequantize_4bit(raw[b], qs).to(torch.float16)
        tensors[b] = w.contiguous()
    for k, v in raw.items():
        if k in used: continue
        tensors[k] = v.to(torch.float16) if v.is_floating_point() else v
    print(f, "dequantized", len(bases), "4-bit matrices")
save_file(tensors, os.path.join(a.out, "model.safetensors"), metadata={"format": "pt"})
cfg.pop("quantization_config", None); cfg["torch_dtype"] = "float16"; cfg["dtype"] = "float16"
json.dump(cfg, open(os.path.join(a.out, "config.json"), "w"), indent=2)
copy_aux(a.src)
n = sum(t.numel() for t in tensors.values()); print("params", n, "-> fp16 model at", a.out)
