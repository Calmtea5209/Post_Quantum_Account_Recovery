#!/bin/bash
# Build the three variants (original and accelerated), print their image IDs, then prove (xpriv and xpub 3 runs each, seed 1 run; about 45 minutes).
# Build only: ./build_and_bench.sh build
set -eu
cd "$(dirname "$0")"; . ./env.sh
cargo build --release --locked --manifest-path eip/zk/host/Cargo.toml
cargo build --release --locked --manifest-path host/Cargo.toml
python3 witness.py
mkdir -p elfs proofs
export RUSTC=$RISC0_HOME/toolchains/v1.97.0-rust-x86_64-unknown-linux-gnu/bin/rustc
for v in seed xpub xpriv seed-fast xpub-fast xpriv-fast; do
  (cd guests/$v && HOME=$BAKE_HOME cargo risczero bake)
  cp guests/$v/elfs/*.elf elfs/$v.elf
done
unset RUSTC
for v in seed xpub xpriv seed-fast xpub-fast xpriv-fast; do echo "image $v $(host/target/release/rescue-bench image-id elfs/$v.elf)"; done
echo "image EIP  $(cat eip/zk/image-id.hex)"
[ "${1:-}" = build ] && exit 0
{
  echo "host: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs), threads=$RAYON_NUM_THREADS, r0vm $(r0vm --version | awk '{print $2}'), $(date -u +%FT%RZ)"
  for r in 1 2 3; do for v in xpriv xpub $([ $r = 1 ] && echo seed); do
    echo "run $r $v load=$(cut -d' ' -f1 /proc/loadavg)"
    /usr/bin/time -f "wall_s=%e peak_rss_kb=%M cpu=%P" host/target/release/rescue-bench prove elfs/$v.elf proofs/$v < witness/$v.bin 2>&1
  done; done
} | tee results_new.txt
python3 tamper_test.py
