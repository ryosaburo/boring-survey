#!/bin/bash
# 実験の run を、同時に N 本まで回す（共用の計算機なので、1 本あたりのスレッドも絞る）。
# 使い方: experiments/lib/queue.sh N LOGDIR "E02_gbm_neighbors base_city" "E03_terrain terrain_all" ...
cd "$(dirname "$0")/../.."
N=$1; LOG=$2; shift 2
export GBM_JOBS=${GBM_JOBS:-6} OMP_NUM_THREADS=${OMP_NUM_THREADS:-6}
for job in "$@"; do
  set -- $job
  while [ "$(jobs -rp | wc -l)" -ge "$N" ]; do wait -n; done
  echo "$(date +%T) 始め $1 $2"
  uv run python experiments/$1/run.py --only $2 > "$LOG/$2.log" 2>&1 &
done
wait
echo "$(date +%T) すべて終わり"
