#!/usr/bin/env python3
"""Build draft (CPU, RUN flag False) notebooks for v3.2 SFT and DPO from the existing v3 notebooks."""
import json, os, copy
R = "/workspace/documind-training-v3"
BT = chr(96)

def load(p): return json.load(open(os.path.join(R, p)))
def src(c): return "".join(c["source"])
def code(s): return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": s.splitlines(True)}
def md(s): return {"cell_type": "markdown", "metadata": {}, "source": s.splitlines(True)}

def flag_cell(flag, name, needs):
    return code(f"""# ===================== RUN SWITCH =====================
# {flag} = False -> draft mode: prints instructions and stops (no downloads, no GPU needed).
# {flag} = True  -> runs the real training (needs GPU T4 x2).
{flag} = False
# ======================================================
print("{flag} =", {flag})
if not {flag}:
    print(\"\"\"
{name} is saved but NOT started.
Depends on: {needs}
To run it:
  1. Settings > Accelerator: GPU T4 x2.  Internet: ON.
  2. In this cell set  {flag} = True
  3. Add-ons > Secrets: make sure HF_TOKEN is attached and switched on.
  4. Save Version > Save & Run All.
\"\"\")
""")

def guard(cells, flag):
    out = []
    for c in cells:
        if c["cell_type"] != "code": out.append(c); continue
        s = src(c)
        s = chr(10).join(("import subprocess; subprocess.run('pip install -q ' + l.split('install',1)[1].replace('-q','').strip(), shell=True)") if l.strip().startswith('%pip install') else l for l in s.splitlines())
        g = f"if not globals().get('{flag}', False):\n    print('[draft] {flag} is False: skipped.')\nelse:\n"
        g += "".join("    " + l if l.strip() else l for l in s.splitlines(True))
        out.append(code(g))
    return out

def save(dirname, slug, cells, datasets):
    d = os.path.join(R, "distill", dirname); os.makedirs(d, exist_ok=True)
    nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
          "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
    for i, c in enumerate(nb["cells"]): c["id"] = f"c{i:02d}"
    fn = slug.replace("-", "_") + ".ipynb"
    json.dump(nb, open(os.path.join(d, fn), "w"), indent=1)
    json.dump({"id": "chamakurilokesh/" + slug, "title": slug, "code_file": fn, "language": "python",
               "kernel_type": "notebook", "is_private": True, "enable_gpu": False, "enable_internet": True,
               "dataset_sources": datasets, "competition_sources": [], "kernel_sources": [], "model_sources": []},
              open(os.path.join(d, "kernel-metadata.json"), "w"), indent=1)
    for c in cells:
        if c["cell_type"] == "code": compile(src(c).replace("%pip","#pip"), fn, "exec")
    print("built", d, fn)

# ---------------- SFT v3.2
sft = load("kaggle_kernel/kaggle_finetune_documind_1b_v3.ipynb")["cells"]
body = [copy.deepcopy(c) for c in sft[1:]]
txt = [src(c) for c in body]
# config cell: new output + HF repos
for i, s in enumerate(txt):
    if "BASE_MODEL   =" in s:
        s = s.replace('OUT_DIR      = "/kaggle/working/documind-1b-v3"', 'OUT_DIR      = "/kaggle/working/documind-1b-v3-2"')
        s = s.replace('HF_REPO      = "LokeshUE/documind-1b-v3" ', 'HF_REPO      = "LokeshUE/documind-1b-v3-2"')
        s = s.replace('HF_DATASET   = None ', 'HF_DATASET   = "LokeshUE/documind-distill-v1"')
        s = s.replace("LR           = 1e-4", "LR           = 5e-5        # continue-training LR (lower than the v3 run)")
        s = s.replace("TRAIN_HOURS_BUDGET = 10.0", "TRAIN_HOURS_BUDGET = 9.0")
        s += '''

def _hf_token():
    try:
        from kaggle_secrets import UserSecretsClient
        return UserSecretsClient().get_secret("HF_TOKEN")
    except Exception:
        return os.environ.get("HF_TOKEN")
HF_TOKEN_ = _hf_token()
# Base: LokeshUE/documind-1b-v3 if it exists on the Hub, else the same base as the v3 run (Qwen2.5-1.5B-Instruct)
try:
    from huggingface_hub import HfApi
    HfApi(token=HF_TOKEN_).model_info("LokeshUE/documind-1b-v3")
    BASE_MODEL = "LokeshUE/documind-1b-v3"
except Exception as e:
    print("LokeshUE/documind-1b-v3 not available (%s); using %s" % (type(e).__name__, BASE_MODEL))
print("BASE_MODEL =", BASE_MODEL, "| OUT =", HF_REPO)
'''
        txt[i] = s
    if "TRAIN_PATH, EVAL_PATH = find_file" in s:
        txt[i] = '''# 3) Data: train_v3_2.jsonl (+ sft_teacher_v1.jsonl) from an attached Kaggle dataset, else HF dataset LokeshUE/documind-distill-v1
def find_file(name):
    hits = glob.glob(f"/kaggle/input/**/{name}", recursive=True)
    return hits[0] if hits else None
def hf_get(name):
    from huggingface_hub import hf_hub_download
    for cand in (name, "merged/" + name, "out_data/" + name):
        try:
            return hf_hub_download(HF_DATASET, cand, repo_type="dataset", token=HF_TOKEN_)
        except Exception:
            pass
    return None
def get(name):
    return find_file(name) or (hf_get(name) if HF_TOKEN_ else None)
def read_jsonl(p, limit=None):
    rows = []
    if not p: return rows
    with open(p, encoding="utf-8") as f:
        for line in f:
            rows.append(json.loads(line))
            if limit and len(rows) >= limit: break
    return rows
P_V32, P_TEACH, EVAL_PATH = get("train_v3_2.jsonl"), get("sft_teacher_v1.jsonl"), get("eval.jsonl")
assert P_V32, "train_v3_2.jsonl not found: run distill/merge_teacher.py --download and upload the outputs to HF dataset LokeshUE/documind-distill-v1 (or a Kaggle dataset)"
train_rows = read_jsonl(P_V32) + read_jsonl(P_TEACH)
seen, dedup = set(), []
for r in train_rows:
    k = json.dumps(r["messages"], ensure_ascii=False, sort_keys=True)
    if k not in seen:
        seen.add(k); dedup.append(r)
train_rows = dedup
random.shuffle(train_rows)
if MAX_TRAIN_ROWS: train_rows = train_rows[:MAX_TRAIN_ROWS]
eval_rows = read_jsonl(EVAL_PATH)
from collections import Counter
print(P_V32, P_TEACH, len(train_rows), "train |", len(eval_rows), "eval")
print("languages:", Counter(r.get("lang", "?") for r in train_rows).most_common())
'''
    if "ADAPTER_DIR = \"/kaggle/working/documind-1b-v3-adapter\"" in s:
        txt[i] = s.replace("documind-1b-v3-adapter", "documind-1b-v3-2-adapter")
    if "base = AutoModelForCausalLM.from_pretrained(BASE_MODEL" in s:
        txt[i] = s.replace("# Documind-1B v3\n", "# Documind-1B v3.2 (teacher-distilled data)\n").replace("Documind-1B v3 (Indic", "Documind-1B v3.2")
    if 'commit_message="Documind-1B v3 (Indic-first QLoRA)"' in s:
        txt[i] = s.replace("Documind-1B v3 (Indic-first QLoRA)", "Documind-1B v3.2 (teacher-distilled SFT)")
    if "documind-1b-v3-q8_0.gguf" in s:
        txt[i] = s.replace("documind-1b-v3-q8_0.gguf", "documind-1b-v3-2-q8_0.gguf")
for i, c in enumerate(body):
    if c["cell_type"] == "code": c["source"] = txt[i].splitlines(True)
head = [md(f"""# Documind-1B v3.2 SFT (step 3 of the v3.2 pipeline)

QLoRA continue-training on {BT}train_v3_2.jsonl{BT} + {BT}sft_teacher_v1.jsonl{BT} (teacher-distilled, Apache-2.0 teachers).
Pushes the merged model to the private repo **LokeshUE/documind-1b-v3-2**.

**Depends on:** step 1 (teacher distillation) finished, and step 2 ({BT}python3 distill/merge_teacher.py --download{BT}) done and its outputs uploaded to the HF dataset LokeshUE/documind-distill-v1.

**How to run:**
1. Settings (right panel) > Accelerator: **GPU T4 x2**. Internet: **ON**.
2. In the next cell set {BT}RUN_SFT = True{BT}.
3. Add-ons > Secrets: make sure **HF_TOKEN** is attached and switched on.
4. **Save Version > Save & Run All**.
"""), flag_cell("RUN_SFT", "Documind-1B v3.2 SFT", "teacher distillation output merged into train_v3_2.jsonl / sft_teacher_v1.jsonl")]
save("kaggle_sft_v32", "documind-1b-v3-2-sft", head + guard(body, "RUN_SFT"), ["chamakurilokesh/documind-v3-chat-data"])

# ---------------- DPO v3.2
dpo = load("kaggle_dpo/documind_1b_v3_dpo.ipynb")["cells"]
body = [copy.deepcopy(c) for c in dpo[1:]]
txt = [src(c) for c in body]
for i, s in enumerate(txt):
    s = s.replace('HF_BASE_REPO = "LokeshUE/documind-1b-v3" ', 'HF_BASE_REPO = "LokeshUE/documind-1b-v3-2"')
    s = s.replace('HF_OUT_REPO  = "LokeshUE/documind-1b-v3-dpo"', 'HF_OUT_REPO  = "LokeshUE/documind-1b-v3-2-dpo"')
    s = s.replace('"/kaggle/working/documind-1b-v3-dpo"', '"/kaggle/working/documind-1b-v3-2-dpo"')
    s = s.replace('"/kaggle/working/documind-1b-v3-dpo-adapter"', '"/kaggle/working/documind-1b-v3-2-dpo-adapter"')
    s = s.replace('glob.glob("/kaggle/input/**/documind-1b-v3/config.json", recursive=True)', 'glob.glob("/kaggle/input/**/documind-1b-v3-2/config.json", recursive=True)')
    s = s.replace('glob.glob("/kaggle/input/**/dpo_pairs.jsonl", recursive=True)', 'glob.glob("/kaggle/input/**/dpo_pairs_v3_2.jsonl", recursive=True)')
    s = s.replace('glob.glob("./**/dpo_pairs.jsonl", recursive=True)', 'glob.glob("./**/dpo_pairs_v3_2.jsonl", recursive=True)')
    s = s.replace('''DATA = (glob.glob("/kaggle/input/**/dpo_pairs_v3_2.jsonl", recursive=True) + glob.glob("./**/dpo_pairs_v3_2.jsonl", recursive=True))[0]''',
                  '''_hits = glob.glob("/kaggle/input/**/dpo_pairs_v3_2.jsonl", recursive=True)
if _hits:
    DATA = _hits[0]
else:
    from huggingface_hub import hf_hub_download
    DATA = None
    for cand in ("dpo_pairs_v3_2.jsonl", "merged/dpo_pairs_v3_2.jsonl", "out_data/dpo_pairs_v3_2.jsonl"):
        try:
            DATA = hf_hub_download("LokeshUE/documind-distill-v1", cand, repo_type="dataset", token=hf_token()); break
        except Exception:
            pass
    assert DATA, "dpo_pairs_v3_2.jsonl not found (attach it as a Kaggle dataset or upload it to HF dataset LokeshUE/documind-distill-v1)"''')
    s = s.replace("# Documind-1B v3-DPO\\n", "# Documind-1B v3.2-DPO\\n").replace("commit_message=\"Documind-1B v3-DPO\"", "commit_message=\"Documind-1B v3.2-DPO\"")
    s = s.replace("push from the box with push_dpo_to_hf.sh", "download the Output tab and push manually")
    txt[i] = s
for i, c in enumerate(body):
    if c["cell_type"] == "code": c["source"] = txt[i].splitlines(True)
head = [md(f"""# Documind-1B v3.2 DPO (step 4 of the v3.2 pipeline)

Short DPO preference pass on {BT}dpo_pairs_v3_2.jsonl{BT} (teacher answer = chosen, current model answer = rejected, plus the existing v3 pairs), on top of the v3.2 SFT model.
Pushes the merged model to the private repo **LokeshUE/documind-1b-v3-2-dpo**.

**Depends on:** step 3 (documind-1b-v3-2-sft) finished and pushed to LokeshUE/documind-1b-v3-2, and dpo_pairs_v3_2.jsonl available in HF dataset LokeshUE/documind-distill-v1 (or attached as a Kaggle dataset).

**How to run:**
1. Settings (right panel) > Accelerator: **GPU T4 x2**. Internet: **ON**.
2. In the next cell set {BT}RUN_DPO = True{BT}.
3. Add-ons > Secrets: make sure **HF_TOKEN** is attached and switched on.
4. **Save Version > Save & Run All** (about 1-3 h).

Afterwards (step 5, on the box): {BT}bash distill/make_gguf_v3_2.sh{BT} builds the Q4_K_M / Q8_0 GGUF files.
"""), flag_cell("RUN_DPO", "Documind-1B v3.2 DPO", "step 3 SFT output LokeshUE/documind-1b-v3-2 and dpo_pairs_v3_2.jsonl")]
save("kaggle_dpo_v32", "documind-1b-v3-2-dpo", head + guard(body, "RUN_DPO"), [])
