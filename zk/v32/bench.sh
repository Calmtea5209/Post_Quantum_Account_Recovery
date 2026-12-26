#!/bin/bash
# CPU benchmark for RISC Zero 3.2.0: accelerated variants 3 runs each, accelerated seed with 2^18 segments 3 runs, original seed 1 run. About 40 minutes.
set -eu
cd "$(dirname "$0")"; . ./env.sh
go() { echo "run $1 $2 load=$(cut -d' ' -f1 /proc/loadavg)"
  /usr/bin/time -f "wall_s=%e peak_rss_kb=%M cpu=%P" host/target/release/rescue-bench prove "elfs/$2.elf" "$3/$2" < "../witness/${2%-fast}.bin" 2>&1; }
H="host: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs), threads=$RAYON_NUM_THREADS, r0vm $(r0vm --version | awk '{print $2}'), $(date -u +%FT%RZ)"
{ echo "$H"; for r in 1 2 3; do for v in xpriv xpub seed; do go $r $v-fast proofs; done; done; } | tee results_cpu.txt
{ echo "$H, segment_po2=18"; export SEGMENT_PO2=18; for r in 1 2 3; do go $r seed-fast proofs_seg18; done; } | tee results_cpu_seg18.txt
go 1 seed proofs | tee -a results_cpu.txt
