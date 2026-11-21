#!/usr/bin/env bash
# Stage B of the DenseUAV benchmark, detached: wait for the Stage A checkpoint, then run the four
# DenseUAV variants on Rung Sac and score them with Feature 4 using one protocol.
#
#   demo 1 -> demo 2 (dataset runs/dataset/run_2): zero-shot (Stage A only), fine-tuned from Stage A on
#     demo 1, trained straight from ImageNet ViT-S on demo 1; Feature 4 = rung_sac_2 scale-search run.
#   demo 2 -> demo 1 (dataset runs/dataset/demo2_to_demo1/run): zero-shot, fine-tuned from Stage A on
#     demo 2; Feature 4 = rung_sac_1 scale-search run.
# Every DenseUAV ranking is frozen (SHA-256) before evaluate.py reads the GPS.
#
# Start:  bash experiments/denseUAV/run_stage_b.sh [stage A name]
# Watch:  tail -f experiments/denseUAV/runs/logs/stage_b_<time>.log
set -euo pipefail

BASE=${1:-baseline}
REPO=/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics
B=$REPO/experiments/denseUAV
D12=$B/runs/dataset/run_2
D21=$B/runs/dataset/demo2_to_demo1/run
LOG=$B/runs/logs/stage_b_$(date +%Y%m%d_%H%M%S).log
mkdir -p "$B/runs/logs"

setsid nohup bash -c "
  set -euo pipefail
  cd '$REPO'
  echo \"Waiting for Stage A ($BASE) \$(date -Is)\"
  # Stage A writes net_119.pth after its last epoch (a finished job can linger as a zombie, so its PID is not checked).
  until [ -f /workspace/DenseUAV/DenseUAV/checkpoints/$BASE/net_119.pth ]; do sleep 60; done
  echo \"Stage A done \$(date -Is)\"
  bash '$B/run_finetune.sh' '$D12' ft_demo1_from_$BASE '$BASE'
  bash '$B/run_finetune.sh' '$D12' scratch_demo1 none
  bash '$B/run_finetune.sh' '$D21' ft_demo2_b7_from_$BASE '$BASE' 7  # 14 classes: batch 7, see run_finetune.sh
  bash '$B/run_features.sh' '$D12' '$BASE' demo2_zero_shot
  bash '$B/run_features.sh' '$D12' ft_demo1_from_$BASE demo2_finetuned_demo1
  bash '$B/run_features.sh' '$D12' scratch_demo1 demo2_scratch_demo1
  bash '$B/run_features.sh' '$D21' '$BASE' demo1_zero_shot
  bash '$B/run_features.sh' '$D21' ft_demo2_b7_from_$BASE demo1_finetuned_demo2
  . /workspace/Feature4/.tools/activate.sh
  L=$B/runs/localization
  python -B -m experiments.denseUAV.evaluate score --dataset '$D12' \
    --denseuav 'DenseUAV zero-shot (DenseUAV train only)' \$L/demo2_zero_shot/run \
    --denseuav 'DenseUAV fine-tuned on demo 1' \$L/demo2_finetuned_demo1/run \
    --denseuav 'DenseUAV trained on demo 1 only (ImageNet start)' \$L/demo2_scratch_demo1/run
  python -B -m experiments.denseUAV.evaluate score --dataset '$D21' \
    --feature4 '$REPO/experiments/rung_sac_1/runs/localization/scale_search_tau_s_20px_R_80px/run' \
    --denseuav 'DenseUAV zero-shot (DenseUAV train only)' \$L/demo1_zero_shot/run \
    --denseuav 'DenseUAV fine-tuned on demo 2' \$L/demo1_finetuned_demo2/run
  echo \"Finished \$(date -Is)\"
" > "$LOG" 2>&1 < /dev/null &

echo $! > "$B/runs/logs/stage_b.pid"
echo "Running in the background, PID $(cat "$B/runs/logs/stage_b.pid")"
echo "Log: $LOG"
