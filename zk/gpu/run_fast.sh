#!/bin/bash
# Start once the GPU has been idle for 30 seconds, wait at most 2 hours
cd "$(dirname "$0")"; . ./env_gpu.sh
idle=0; for i in $(seq 1440); do
  if [ -z "$(nvidia-smi -i "$CUDA_VISIBLE_DEVICES" --query-compute-apps=pid --format=csv,noheader)" ]; then idle=$((idle+1)); else idle=0; fi
  [ $idle -ge 6 ] && break; sleep 5
done
[ $idle -ge 6 ] || { echo "GPU still in use, aborting"; exit 3; }
set -e
VARIANTS="xpriv-fast xpub-fast seed-fast seed" PROOFS=proofs_fast bash bench_gpu.sh 5 results_gpu_fast.txt
SEGMENT_PO2=18 VARIANTS="seed-fast seed" PROOFS=proofs_seg18 bash bench_gpu.sh 5 results_gpu_seg18.txt
