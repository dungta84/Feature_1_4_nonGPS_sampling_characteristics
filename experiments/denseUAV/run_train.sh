#!/usr/bin/env bash
# Stage A of the DenseUAV benchmark: train the DenseUAV baseline (train_test_local.sh defaults:
# ViTS-224, SingleBranch, avg pool, CE + WeightedSoftTriplet + KL, 120 epochs) on the DenseUAV
# train split, then score it on the DenseUAV test split (Recall@K / AP, SDM@K), detached.
#
# Start:  bash experiments/denseUAV/run_train.sh [name]     (default name: baseline)
# Watch:  tail -f experiments/denseUAV/runs/logs/train_<name>_<time>.log
# Stop:   kill -- -$(cat experiments/denseUAV/runs/logs/train.pid)
#
# The DenseUAV code is not modified. It writes its checkpoint to
# /workspace/DenseUAV/DenseUAV/checkpoints/<name>/ (net_119.pth, opts.yaml, train.log).
set -euo pipefail

NAME=${1:-baseline}
REPO=/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics
DENSE=/workspace/DenseUAV/DenseUAV
ROOT=$DENSE/Dataset/DenseUAV
LOGS=$REPO/experiments/denseUAV/runs/logs
LOG=$LOGS/train_${NAME}_$(date +%Y%m%d_%H%M%S).log

if [ -e "$DENSE/checkpoints/$NAME" ]; then
  echo "Checkpoint folder $DENSE/checkpoints/$NAME exists; choose another name" >&2
  exit 1
fi
mkdir -p "$LOGS" "$DENSE/checkpoints" /workspace/Feature4/.tmp/denseuav

setsid nohup bash -c "
  set -e
  export TMPDIR=/workspace/Feature4/.tmp HF_HOME=/workspace/Feature4/.tmp/denseuav/hf \
         TORCH_HOME=/workspace/Feature4/.tmp/denseuav/torch MPLBACKEND=Agg PYTHONDONTWRITEBYTECODE=1
  PY=/workspace/DenseUAV/.venv/bin/python
  cd '$DENSE'
  echo \"Started \$(date -Is), name=$NAME\"
  \$PY train.py --name $NAME --data_dir '$ROOT/train' --gpu_ids 0 --sample_num 1 --block 1 --lr 0.01 \
      --num_worker 8 --head SingleBranch --head_pool avg --num_bottleneck 512 --backbone ViTS-224 \
      --h 224 --w 224 --batchsize 16 --load_from no --ra satellite --re satellite --cj no --rr uav \
      --cls_loss CELoss --feature_loss WeightedSoftTripletLoss --kl_loss KLLoss
  echo \"Training finished \$(date -Is)\"
  cd checkpoints/$NAME
  \$PY test.py --name $NAME --test_dir '$ROOT/test' --gpu_ids 0 --num_worker 8
  \$PY evaluate_gpu.py
  \$PY evaluateDistance.py --root_dir '$ROOT'
  echo \"Finished \$(date -Is)\"
" > "$LOG" 2>&1 < /dev/null &

echo $! > "$LOGS/train.pid"
echo "Running in the background, PID $(cat "$LOGS/train.pid")"
echo "Log: $LOG"
