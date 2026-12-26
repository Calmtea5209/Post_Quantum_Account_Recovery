#!/bin/bash
# Prove the three variants with the CUDA build of r0vm, N runs each (default 5). Proofs go to gpu/proofs/, measurements to gpu/results_gpu.txt.
# Accelerated: VARIANTS="xpriv-fast xpub-fast seed-fast seed" PROOFS=proofs_fast ./bench_gpu.sh 5 results_gpu_fast.txt
# Segment size: SEGMENT_PO2=18 ./bench_gpu.sh ...
# Build first (see "GPU" in the README). Select the GPU with GPU_UUID; the script exits if the GPU is already in use.
set -eu
cd "$(dirname "$0")"; . ./env_gpu.sh
N=${1:-5}; OUT=${2:-results_gpu.txt}; PROOFS=${PROOFS:-proofs}; BENCH=${BENCH:-../host/target/release/rescue-bench}; U=$CUDA_VISIBLE_DEVICES; ELFS=${ELFS:-../elfs}
export RISC0_SERVER_PATH=${R0VM:-$RISC0_SERVER_PATH}
apps() { nvidia-smi -i "$U" --query-compute-apps=pid,used_memory --format=csv,noheader,nounits; }
[ -z "$(apps)" ] || { echo "GPU $U is in use, aborting"; exit 1; }
mkdir -p "$PROOFS"
{
  echo "gpu: $(nvidia-smi -i "$U" --query-gpu=name,driver_version,memory.total,power.limit --format=csv,noheader), nvcc $(nvcc --version | sed -n 's/.*release \([0-9.]*\).*/\1/p'), r0vm $("$RISC0_SERVER_PATH" --version | awk '{print $2}') (cuda), host threads=$RAYON_NUM_THREADS, segment_po2=${SEGMENT_PO2:-default}, $(date -u +%FT%RZ)"
  for r in $(seq "$N"); do for v in ${VARIANTS:-xpriv xpub seed}; do
    echo "run $r $v load=$(cut -d' ' -f1 /proc/loadavg)"
    ( while :; do nvidia-smi -i "$U" --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits
        apps | wc -l | sed 's/^/apps /'; sleep 0.2; done ) > smi.tmp & S=$!
    /usr/bin/time -f "wall_s=%e peak_rss_kb=%M cpu=%P" "$BENCH" prove "$ELFS/$v.elf" "$PROOFS/$v" < ../witness/${v%-fast}.bin 2>&1
    kill $S; wait $S 2>/dev/null || true
    awk '/^apps/{if($2>a)a=$2;next}{gsub(",","");if($1>m)m=$1;if($2>u)u=$2}END{print "gpu_peak_mib="m" gpu_util_max="u" gpu_procs_max="a}' smi.tmp
  done; done
  rm -f smi.tmp
} | tee "$OUT"
