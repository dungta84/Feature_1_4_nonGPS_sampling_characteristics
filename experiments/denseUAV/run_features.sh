#!/usr/bin/env bash
# Extract DenseUAV features for the Rung Sac test set of an export_dataset.py run with DenseUAV's own test.py, then freeze
# the gallery ranking (SHA-256) before any GPS is read.
#
# Usage: bash experiments/denseUAV/run_features.sh <dataset run> <checkpoint name> [label]
# Output: experiments/denseUAV/runs/localization/<label>/run*/ with inference/ (DenseUAV's
# pytorch_result_1.mat, inference_time.txt, opts.yaml, rankings.csv) and prediction_manifest.json.
set -euo pipefail

DATASET=$(realpath "$1")
CKPT=$2
LABEL=${3:-denseuav_$CKPT}
REPO=/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics
DENSE=/workspace/DenseUAV/DenseUAV
SRC=$DENSE/checkpoints/$CKPT
[ -f "$SRC/net_119.pth" ] || { echo "Missing $SRC/net_119.pth" >&2; exit 1; }

PARENT=$REPO/experiments/denseUAV/runs/localization/$LABEL
mkdir -p "$PARENT"
n=1; RUN=$PARENT/run
while [ -e "$RUN" ]; do n=$((n + 1)); RUN=$PARENT/run_$n; done
mkdir -p "$RUN/inference"
TEST=$(python3 -c "import json,sys; c=json.load(open(sys.argv[1]))['config']['test']; print(c.get('name', 'test_demo2'))" "$DATASET/summary.json")
cp "$SRC/opts.yaml" "$RUN/inference/"

export TMPDIR=/workspace/Feature4/.tmp MPLBACKEND=Agg PYTHONDONTWRITEBYTECODE=1
cd "$RUN/inference"
/workspace/DenseUAV/.venv/bin/python "$DENSE/test.py" --name "$CKPT" --test_dir "$DATASET/$TEST" \
    --gpu_ids 0 --num_worker 4 --checkpoint "$SRC/net_119.pth" > test_stdout.log 2>&1
cd "$REPO"
. /workspace/Feature4/.tools/activate.sh
python -B -m experiments.denseUAV.evaluate freeze --run "$RUN" --dataset "$DATASET" --checkpoint "$SRC/net_119.pth"
