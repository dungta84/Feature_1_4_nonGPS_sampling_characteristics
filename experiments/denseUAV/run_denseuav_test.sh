#!/usr/bin/env bash
# Score a DenseUAV checkpoint on the DenseUAV test split with DenseUAV's own test.py, evaluate_gpu.py
# (Recall@K, AP) and evaluateDistance.py (SDM@K), with every output inside experiments/denseUAV/runs/.
#
# The dataset is read through a symlink view that skips hidden folders: a Jupyter
# `.ipynb_checkpoints/` copy inside test/gallery_satellite/000009 makes test.py crash (int() of the
# folder name) and would add a duplicate gallery image. The dataset itself is not modified.
#
# Usage: bash experiments/denseUAV/run_denseuav_test.sh [checkpoint name]    (default: baseline)
set -euo pipefail

CKPT=${1:-baseline}
REPO=/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics
DENSE=/workspace/DenseUAV/DenseUAV
ROOT=$DENSE/Dataset/DenseUAV
SRC=$DENSE/checkpoints/$CKPT
B=$REPO/experiments/denseUAV/runs
[ -f "$SRC/net_119.pth" ] || { echo "Missing $SRC/net_119.pth" >&2; exit 1; }

VIEW=$B/denseuav_test_view
if [ ! -f "$VIEW/complete" ]; then
  rm -rf "$VIEW"; mkdir -p "$VIEW/test"
  ln -s "$ROOT/Dense_GPS_ALL.txt" "$VIEW/Dense_GPS_ALL.txt"
  for split in query_drone gallery_satellite; do
    (cd "$ROOT/test/$split" && find . -mindepth 2 -maxdepth 2 -type f -not -path '*/.*') | while read -r f; do
      mkdir -p "$VIEW/test/$split/$(dirname "$f")"
      ln -s "$ROOT/test/$split/$f" "$VIEW/test/$split/$f"
    done
  done
  touch "$VIEW/complete"
fi

PARENT=$B/denseuav_test/$CKPT
mkdir -p "$PARENT"
n=1; RUN=$PARENT/run
while [ -e "$RUN" ]; do n=$((n + 1)); RUN=$PARENT/run_$n; done
mkdir -p "$RUN"
cp "$SRC/opts.yaml" "$RUN/"
export TMPDIR=/workspace/Feature4/.tmp MPLBACKEND=Agg PYTHONDONTWRITEBYTECODE=1
PY=/workspace/DenseUAV/.venv/bin/python
cd "$RUN"
{
  echo "Query files $(find "$VIEW/test/query_drone" -type l | wc -l), gallery files $(find "$VIEW/test/gallery_satellite" -type l | wc -l)"
  $PY "$DENSE/test.py" --name "$CKPT" --test_dir "$VIEW/test" --gpu_ids 0 --num_worker 8 --checkpoint "$SRC/net_119.pth"
  $PY "$DENSE/evaluate_gpu.py"
  $PY "$DENSE/evaluateDistance.py" --root_dir "$VIEW"
} 2>&1 | tee "$RUN/denseuav_test.log"
echo "Output: $RUN"
