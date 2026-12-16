# Documind-1B teacher distillation (Apache-2.0 teachers only). Phases run as subprocesses.
import os, sys, json, glob, time, subprocess, shutil
START = time.time()
TOTAL_BUDGET_H = float(os.environ.get("TOTAL_BUDGET_H", "11.0"))   # Kaggle hard limit is 12h
DEADLINE = START + TOTAL_BUDGET_H * 3600
W = "/kaggle/working"; OUT = W + "/teacher_out"; os.makedirs(OUT, exist_ok=True)

def sh(cmd):
    print("$", cmd, flush=True); r = subprocess.run(cmd, shell=True); return r.returncode

# 1) deps (vLLM 0.8.5 still has the V0 engine that runs on T4 / sm75; supports Qwen3 + Mistral)
# Kaggle's image now ships Python 3.13, and vllm 0.8.5.post1 needs Python < 3.13, so install it into a
# separate Python 3.12 environment (created with uv) and run every gen.py phase with that interpreter.
PY = sys.executable
if sys.version_info >= (3, 13):
    VENV = W + "/py312"
    sh("pip install -q uv 2>&1 | tail -2")
    sh(f"uv venv --python 3.12 {VENV} 2>&1 | tail -3")
    if os.path.exists(VENV + "/bin/python"):
        PY = VENV + "/bin/python"
        sh(f"uv pip install --python {PY} 'vllm==0.8.5.post1' 'transformers>=4.51.1,<5' 'bitsandbytes>=0.45.3' 2>&1 | tail -3")
    else:
        print("could not create the Python 3.12 env; falling back to the default interpreter", flush=True)
if PY == sys.executable:
    sh(f"{PY} -m pip install -q 'vllm==0.8.5.post1' 'transformers>=4.51.1,<5' 'bitsandbytes>=0.45.3' 2>&1 | tail -3")
_chk = subprocess.run([PY, "-c", "import sys, vllm; print('gen python', sys.version.split()[0], '| vllm', vllm.__version__)"],
                      capture_output=True, text=True)
print(_chk.stdout.strip() or _chk.stderr.strip()[-800:], flush=True)
if _chk.returncode != 0:
    raise RuntimeError("vllm could not be installed/imported - stopping so the failure is visible")
sh("nvidia-smi --query-gpu=name,memory.total --format=csv")

# 2) inputs
src = glob.glob("/kaggle/input/**/prompts.jsonl", recursive=True)
assert src, "prompts.jsonl not found under /kaggle/input"
DATA = os.path.dirname(src[0]); print("data:", DATA)
for fn in ("quality.py", "gen.py"):
    p = glob.glob(f"/kaggle/input/**/{fn}", recursive=True)
    if p: shutil.copy(p[0], W + "/" + fn)
prompts = [json.loads(l) for l in open(src[0], encoding="utf-8")]
INDIC = [p for p in prompts if p["task"] in ("native", "romanized", "lang_switch")]
OTHER = [p for p in prompts if p["task"] not in ("native", "romanized", "lang_switch")]
def dump(rows, path):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows: f.write(json.dumps(r, ensure_ascii=False) + "\n")
dump(INDIC, W + "/p_indic.jsonl"); dump(OTHER, W + "/p_other.jsonl")
print(len(INDIC), "indic/romanized prompts;", len(OTHER), "en/code/de prompts", flush=True)

try:
    from kaggle_secrets import UserSecretsClient
    os.environ["HF_TOKEN"] = UserSecretsClient().get_secret("HF_TOKEN")
    os.environ["HUGGING_FACE_HUB_TOKEN"] = os.environ["HF_TOKEN"]
    print("HF token loaded from Kaggle secret", flush=True)
except Exception as e:
    print("no HF secret (student phase + HF upload will be skipped):", type(e).__name__, flush=True)

def phase(name, model, prompts_path, frac_end, quant="", tp=2, role="teacher", extra=""):
    dl = min(DEADLINE, START + frac_end * TOTAL_BUDGET_H * 3600)
    if time.time() > dl - 600:
        print(f"skip {name}: no time", flush=True); return 1
    cmd = (f"cd {W} && {PY} gen.py --phase {name} --model {model} --tp {tp} --prompts {prompts_path} "
           f"--out {OUT}/{name}.jsonl --deadline {dl} --role {role} {extra}" + (f" --quant {quant}" if quant else ""))
    rc = sh(cmd); print(f"phase {name} rc={rc}", flush=True); return rc

# 3) Phase A: Sarvam-M (Apache-2.0, Indic + romanized specialist), pre-quantized bnb-4bit, TP=2 on 2xT4.
TEACHER_A = os.environ.get("TEACHER_A", "neuralnets/sarvam-m-4bit-q")
rc = phase("A_sarvam_m", TEACHER_A, W + "/p_indic.jsonl", 0.62, quant="bitsandbytes")
if rc != 0:   # fallback 1: pipeline parallel instead of tensor parallel
    rc = phase("A_sarvam_m", TEACHER_A, W + "/p_indic.jsonl", 0.62, quant="bitsandbytes", tp=1,
               extra="--pp 2 --max_model_len 3072")
if rc != 0:   # fallback 2: Qwen3-8B-AWQ (Apache-2.0) on the Indic prompts too
    phase("A_qwen3_8b", "Qwen/Qwen3-8B-AWQ", W + "/p_indic.jsonl", 0.62, quant="awq")

# 4) Phase B: Qwen3-8B-AWQ (Apache-2.0) for English / code / German prompts
phase("B_qwen3_8b", "Qwen/Qwen3-8B-AWQ", W + "/p_other.jsonl", 0.85, quant="awq")

# 5) Phase C: current student (rejected side for DPO), only for prompts with an accepted teacher answer
acc = set()
for fn in glob.glob(OUT + "/[AB]_*.jsonl"):
    for l in open(fn, encoding="utf-8"):
        r = json.loads(l)
        if r["ok"]: acc.add(r["id"])
sysp = glob.glob("/kaggle/input/**/documind_system_prompt.txt", recursive=True)
sysmsg = open(sysp[0], encoding="utf-8").read() if sysp else ""
stud = [dict(p, student_system=sysmsg) for p in prompts if p["id"] in acc]
dump(stud, W + "/p_student.jsonl")
print("teacher-accepted prompts:", len(acc), flush=True)
if os.environ.get("HF_TOKEN") and stud:
    for repo in ("LokeshUE/documind-1b-v3", "LokeshUE/documind-1b"):
        if phase("C_student", repo, W + "/p_student.jsonl", 0.97, tp=1, role="student",
                 extra="--max_tokens 700 --chunk 512") == 0:
            break

# 6) summary + optional private HF dataset upload (push artifacts early)
summ = {}
for fn in sorted(glob.glob(OUT + "/*.jsonl")):
    n = ok = 0; why = {}
    for l in open(fn, encoding="utf-8"):
        r = json.loads(l); n += 1; ok += r["ok"]; why[r["why"]] = why.get(r["why"], 0) + 1
    summ[os.path.basename(fn)] = {"rows": n, "ok": ok, "why": why}
summ["elapsed_h"] = round((time.time() - START) / 3600, 2)
json.dump(summ, open(OUT + "/summary.json", "w"), indent=1)
print(json.dumps(summ, indent=1), flush=True)
if os.environ.get("HF_TOKEN") and os.environ.get("PUSH_HF", "1") == "1":
    try:
        from huggingface_hub import HfApi
        api = HfApi(token=os.environ["HF_TOKEN"])
        repo = "LokeshUE/documind-distill-v1"
        api.create_repo(repo, repo_type="dataset", private=True, exist_ok=True)
        api.upload_folder(folder_path=OUT, repo_id=repo, repo_type="dataset", path_in_repo="teacher_out",
                          commit_message="teacher distillation outputs")
        print("uploaded to private HF dataset", repo, flush=True)
    except Exception as e:
        print("HF upload failed:", type(e).__name__, str(e)[:200], flush=True)
