#!/usr/bin/env python3
"""Build the Kaggle teacher notebook.
  python3 make_teacher_notebook.py         -> kaggle_teacher/      draft: RUN_DISTILL = False, CPU (no GPU slot)
  python3 make_teacher_notebook.py --run   -> kaggle_teacher_run/  real run: RUN_DISTILL = True, GPU T4 x2
"""
import json, os, shutil, sys
H = os.path.dirname(os.path.abspath(__file__))
RUN_ON = "--run" in sys.argv
K = os.path.join(H, "kaggle_teacher_run" if RUN_ON else "kaggle_teacher"); os.makedirs(K, exist_ok=True)
DS = os.path.join(H, "kaggle_teacher_dataset")
src = open(os.path.join(H, "kaggle_teacher", "main_cell.py"), encoding="utf-8").read()
FLAG = r'''# ===================== RUN SWITCH =====================
# RUN_DISTILL = False  -> draft mode: prints instructions and stops (no downloads, no GPU needed).
# RUN_DISTILL = True   -> runs the teacher distillation (needs GPU T4 x2).
RUN_DISTILL = False
# ======================================================
import os
if os.environ.get("DISTILL_RUN") == "1":
    RUN_DISTILL = True
print("RUN_DISTILL =", RUN_DISTILL)
if not RUN_DISTILL:
    print("""
Documind-1B teacher distillation is saved but NOT started.
To run it yourself:
  1. Settings > Accelerator: GPU T4 x2.  Internet: ON.
  2. In this cell set  RUN_DISTILL = True
  3. Add-ons > Secrets: make sure HF_TOKEN is attached (needed for the current-model answers and the private HF upload).
  4. Save Version > Save & Run All (up to ~11 h).
Results: /kaggle/working/teacher_out/ and private HF dataset LokeshUE/documind-distill-v1.
""")
'''
if RUN_ON:
    FLAG = FLAG.replace("\nRUN_DISTILL = False\n", "\nRUN_DISTILL = True\n")
GUARD = "if not globals().get('RUN_DISTILL', False):\n    print('[draft] RUN_DISTILL is False: distillation skipped.')\nelse:\n" + "".join("    " + l if l.strip() else l for l in src.splitlines(True))
cells = [{"cell_type": "markdown", "metadata": {}, "source": [
      "# Documind-1B teacher distillation (step 1 of the v3.2 pipeline)\n", "\n",
      "**How to run:**\n",
      "1. Settings (right panel) > Accelerator: **GPU T4 x2**. Internet: **ON**.\n",
      "2. In the next cell set `RUN_DISTILL = True`.\n",
      "3. Add-ons > Secrets: make sure **HF_TOKEN** is attached and switched on for this notebook.\n",
      "4. **Save Version > Save & Run All** (takes up to ~11 h).\n", "\n",
      "Teachers (Apache-2.0): sarvamai/sarvam-m (via neuralnets/sarvam-m-4bit-q bnb-4bit), Qwen/Qwen3-8B-AWQ. ",
      "Writes teacher_out/*.jsonl with a quality filter and uploads them to the private HF dataset LokeshUE/documind-distill-v1. ",
      "Next step: `merge_teacher.py --download` builds train_v3_2 / sft_teacher_v1 / dpo_pairs_v3_2, then documind-1b-v3-2-sft."]},
    {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": FLAG.splitlines(True)},
    {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": GUARD.splitlines(True)}]
nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                   "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
json.dump(nb, open(os.path.join(K, "documind_teacher_distill.ipynb"), "w"), indent=1)
meta = {"id": "chamakurilokesh/documind-teacher-distill", "title": "documind-teacher-distill",
        "code_file": "documind_teacher_distill.ipynb", "language": "python", "kernel_type": "notebook",
        "is_private": True, "enable_gpu": RUN_ON, "enable_internet": True,
        "dataset_sources": ["chamakurilokesh/documind-distill-prompts"], "competition_sources": [],
        "kernel_sources": [], "model_sources": []}
if RUN_ON:
    meta["machine_shape"] = "NvidiaTeslaT4"
json.dump(meta, open(os.path.join(K, "kernel-metadata.json"), "w"), indent=1)
if RUN_ON: shutil.copy(os.path.join(H, "kaggle_teacher", "gen.py"), os.path.join(K, "gen.py"))
shutil.copy(os.path.join(H, "quality.py"), os.path.join(DS, "quality.py"))
shutil.copy(os.path.join(H, "kaggle_teacher", "gen.py"), os.path.join(DS, "gen.py"))
print("built", K, os.listdir(K), "gpu" if RUN_ON else "cpu-draft")
