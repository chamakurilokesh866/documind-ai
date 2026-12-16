#!/usr/bin/env bash
# Push the teacher-distillation GPU run (RUN_DISTILL = True, T4 x2) as soon as a Kaggle GPU slot is free.
# The saved CPU draft (RUN_DISTILL = False, status COMPLETE, enable_gpu=false) counts as "not yet run".
# Keeps one slot for the existing DPO routine when the v3 SFT kernel has finished but DPO has not started yet.
# Usage: bash distill/launch_teacher.sh [--once]      (--once = single check, exit 3 if no slot)
set -u
cd "$(dirname "$0")/.."
export KAGGLE_API_TOKEN="$KAGGLE_KEY" KAGGLE_USERNAME=ChamakuriLokesh
K=.venv/bin/kaggle
SLUG=chamakurilokesh/documind-teacher-distill
GPU_KERNELS="chamakurilokesh/documind-1b-v3-indic-qlora chamakurilokesh/codemind-1b-qlora chamakurilokesh/documind-1b-v3-dpo chamakurilokesh/visionmind-1b-imagegen chamakurilokesh/kaggle-finetune-documind-v2-deepseek chamakurilokesh/documind-1b-finetune"
LOG=distill/launch_teacher.log
st() { $K kernels status "$1" 2>/dev/null | grep -oE 'KernelWorkerStatus\.[A-Z_]+' | sed 's/.*\.//'; }
teacher_gpu() {
  rm -rf /tmp/teacher_meta && mkdir -p /tmp/teacher_meta
  $K kernels pull $SLUG -p /tmp/teacher_meta -m >/dev/null 2>&1
  grep -qE '"enable_gpu": *true' /tmp/teacher_meta/kernel-metadata.json && echo yes || echo no
}
while true; do
  me=$(st $SLUG)
  if [ "$me" = "RUNNING" ] || [ "$me" = "QUEUED" ]; then echo "$(date '+%F %T %Z') teacher kernel already $me" | tee -a $LOG; exit 0; fi
  if [ "$me" = "COMPLETE" ] && [ "$(teacher_gpu)" = "yes" ]; then echo "$(date '+%F %T %Z') teacher GPU run already COMPLETE" | tee -a $LOG; exit 0; fi
  busy=0; v3=""; dpo="none"
  for k in $GPU_KERNELS; do
    s=$(st $k)
    [ "$k" = chamakurilokesh/documind-1b-v3-indic-qlora ] && v3=$s
    [ "$k" = chamakurilokesh/documind-1b-v3-dpo ] && [ -n "$s" ] && dpo=$s
    case "$s" in RUNNING|QUEUED) busy=$((busy+1));; esac
  done
  need=1
  if [ "$v3" = "COMPLETE" ] && [ "$dpo" = "none" ]; then need=2; fi
  free=$((2-busy))
  echo "$(date '+%F %T %Z') busy=$busy free=$free need=$need v3=$v3 dpo=$dpo teacher=${me:-none}" | tee -a $LOG
  if [ $free -ge $need ]; then
    python3 distill/make_teacher_notebook.py --run >/dev/null
    out=$($K kernels push -p distill/kaggle_teacher_run --accelerator NvidiaTeslaT4 2>&1); rc=$?
    echo "$out" | tee -a $LOG
    if [ $rc -eq 0 ] && ! echo "$out" | grep -qiE 'error|exceed|limit|quota'; then echo "PUSHED $SLUG (GPU run)" | tee -a $LOG; exit 0; fi
  fi
  case " $* " in *" --once "*) exit 3;; esac
  sleep 600
done
