#!/bin/bash
# GPU benchmark for RISC Zero 3.2.0: start once the GPU has been idle for 30 seconds, wait at most 3 hours
cd "$(dirname "$0")"; . ./env_gpu.sh
idle=0; for i in $(seq 2160); do
  if [ -z "$(nvidia-smi -i "$CUDA_VISIBLE_DEVICES" --query-compute-apps=pid --format=csv,noheader)" ]; then idle=$((idle+1)); else idle=0; fi
  [ $idle -ge 6 ] && break; sleep 5
done
[ $idle -ge 6 ] || { echo "GPU still in use, aborting"; exit 3; }
R0VM=$PWD/r0vm-cuda-3.2.0 ELFS=../v32/elfs BENCH=../v32/host/target/release/rescue-bench PROOFS=proofs32 VARIANTS="xpriv-fast xpub-fast seed-fast seed" bash bench_gpu.sh 5 results_gpu32.txt
