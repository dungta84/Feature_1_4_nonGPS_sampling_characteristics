#!/usr/bin/env bash
# Rung Sac demo 1: localize the 48 query images against the default database
# (tau_s = 20 px, R = 80 px, 275 vertices), detached from the terminal.
#
# Start (returns at once; the job keeps running after logout or closing the SSH/terminal):
#   bash experiments/rung_sac_1/run_scale_search.sh            # default tau_s = 20, R = 80
#   bash experiments/rung_sac_1/run_scale_search.sh 20 80      # explicit pair
# Watch:  tail -f experiments/rung_sac_1/runs/logs/scale_search_tau_s_20px_R_80px_<time>.log
# Stop:   kill -- -$(cat experiments/rung_sac_1/runs/logs/scale_search.pid)
#
# The job stops if the server itself is shut down or rebooted.
set -euo pipefail

TAU=${1:-20}
RADIUS=${2:-80}
REPO=/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics
DATA=/workspace/Feature4/Dataset/Rung_Sac_1
LOGS=$REPO/experiments/rung_sac_1/runs/logs
STAMP=$(date +%Y%m%d_%H%M%S)
LOG=$LOGS/scale_search_tau_s_${TAU}px_R_${RADIUS}px_${STAMP}.log

mkdir -p "$LOGS" /workspace/Feature4/.tmp
cd "$REPO"

setsid nohup bash -c "
  . /workspace/Feature4/.tools/activate.sh
  export TMPDIR=/workspace/Feature4/.tmp MPLBACKEND=Agg
  echo \"Started \$(date -Is), tau_s=$TAU px, R=$RADIUS px\"
  python -B -m experiments.rung_sac_1.scale_search \
    --queries '$DATA/Rung_Sac_Demo_1' --reference '$DATA/Rung_Sac_demo.png' \
    --tau $TAU --radius $RADIUS
  rc=\$?
  echo \"Finished \$(date -Is), exit code \$rc\"
" > "$LOG" 2>&1 < /dev/null &

echo $! > "$LOGS/scale_search.pid"
echo "Running in the background, PID $(cat "$LOGS/scale_search.pid")"
echo "Log: $LOG"
