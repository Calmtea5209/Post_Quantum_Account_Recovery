#!/bin/bash
# CPU benchmark: the three accelerated variants, 5 runs each, about 17 minutes.
set -eu
cd "$(dirname "$0")"; . ./env.sh
mkdir -p proofs_fast
go() { echo "run $1 $2 load=$(cut -d' ' -f1 /proc/loadavg)"
  /usr/bin/time -f "wall_s=%e peak_rss_kb=%M cpu=%P" host/target/release/rescue-bench prove "elfs/$2.elf" "$3" < "witness/${2%-fast}.bin" 2>&1; }
{
  echo "host: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs), threads=$RAYON_NUM_THREADS, r0vm $(r0vm --version | awk '{print $2}'), $(date -u +%FT%RZ)"
  for r in 1 2 3 4 5; do for v in xpriv xpub seed; do go $r $v-fast proofs_fast/$v; done; done
} | tee results_fast.txt
for v in seed xpub xpriv; do cmp proofs_fast/$v.journal proofs/$v.journal; done; echo journals-identical
