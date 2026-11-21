#!/usr/bin/env bash
# Stage B of the DenseUAV benchmark: train on the Rung Sac training set of an export_dataset.py run
# (folder name from its summary.json), foreground. Settings are fixed before any test result:
#   from a Stage A checkpoint: same model and augmentations, lr 0.001 (one tenth of Stage A),
#     the classifier re-initialised (DenseUAV's load_params skips tensors whose shape differs);
#   base "none": straight from the ImageNet ViT-S weights (DenseUAV's --load_from no), lr 0.01 as Stage A.
# Always 120 epochs (DenseUAV saves only net_119.pth). Batch 16 by default; DenseUAV's train.py skips
# every batch smaller than the batch size, so a set with fewer classes than 16 (demo 2: 14) needs a
# divisor of its class count (demo 2: 7), otherwise nothing is learned (all losses 0).
#
# Usage: bash experiments/denseUAV/run_finetune.sh <dataset run> <name> [stage A name | none] [batch]
set -euo pipefail

DATASET=$(realpath "$1")
NAME=$2
BASE=${3:-baseline}
BATCH=${4:-16}
REPO=/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics
DENSE=/workspace/DenseUAV/DenseUAV
LOGS=$REPO/experiments/denseUAV/runs/logs
LOG=$LOGS/finetune_${NAME}_$(date +%Y%m%d_%H%M%S).log

[ -e "$DENSE/checkpoints/$NAME" ] && { echo "Checkpoint folder $NAME exists; choose another name" >&2; exit 1; }
TRAIN=$(python3 -c "import json,sys; c=json.load(open(sys.argv[1]))['config']['train']; print(c.get('name', 'train_demo1'))" "$DATASET/summary.json")
if [ "$BASE" = none ]; then
  LOAD=no; LR=0.01
else
  [ -f "$DENSE/checkpoints/$BASE/net_119.pth" ] || { echo "Missing Stage A checkpoint $BASE" >&2; exit 1; }
  LOAD=checkpoints/$BASE/net_119.pth; LR=0.001
fi
mkdir -p "$LOGS"
export TMPDIR=/workspace/Feature4/.tmp HF_HOME=/workspace/Feature4/.tmp/denseuav/hf \
       TORCH_HOME=/workspace/Feature4/.tmp/denseuav/torch MPLBACKEND=Agg PYTHONDONTWRITEBYTECODE=1
cd "$DENSE"
{
  echo "Started $(date -Is), name=$NAME, from $BASE, lr $LR, batch $BATCH, data $DATASET/$TRAIN"
  /workspace/DenseUAV/.venv/bin/python train.py --name "$NAME" --data_dir "$DATASET/$TRAIN" --gpu_ids 0 \
      --sample_num 1 --block 1 --lr $LR --num_worker 8 --head SingleBranch --head_pool avg --num_bottleneck 512 \
      --backbone ViTS-224 --h 224 --w 224 --batchsize $BATCH --load_from "$LOAD" \
      --ra satellite --re satellite --cj no --rr uav --cls_loss CELoss --feature_loss WeightedSoftTripletLoss \
      --kl_loss KLLoss --num_epochs 120
  echo "Finished $(date -Is)"
} 2>&1 | tee "$LOG"
