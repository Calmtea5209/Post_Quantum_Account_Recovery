#!/bin/bash
# Rebuild the three variants (original and accelerated), the benchmark tool and the ported EIP-8425 verifier with RISC Zero 3.2.0.
set -euo pipefail
cd "$(dirname "$0")"; . ./env.sh
cargo build --release --locked --manifest-path host/Cargo.toml
mkdir -p elfs proofs proofs_seg18
export RUSTC=$RISC0_HOME/toolchains/v1.97.0-rust-x86_64-unknown-linux-gnu/bin/rustc
for v in seed xpub xpriv; do for s in "" -fast; do
  (cd guests/$v$s && HOME=$BAKE_HOME cargo risczero bake 2>&1 | tail -1); cp guests/$v$s/elfs/*.elf elfs/$v$s.elf
  echo "image $v$s $(host/target/release/rescue-bench image-id elfs/$v$s.elf)"
done; done | tee images.txt
unset RUSTC
# Verifier: same logic as the draft; only the dependency versions, control ID list, pinned test values and image ID change
for s in "" -fast; do
  D=eip$s; rm -rf $D; mkdir -p $D; cp -r ../eip/zk $D/ ; rm -rf $D/zk/host/target
  sed -i 's/=3\.1\.0/=3.2.0/; s/risc0-circuit-recursion = { version = "=4\.1\.0"/risc0-circuit-recursion = { version = "=4.2.0"/' $D/zk/host/Cargo.toml
  sed -i 's/e6feef13db7aed4a731c7b0852de1f5c89b137726073f625d05333184d3a551d/361e9e5b78c94f38bce5bb51b4c8c0464ade2e6b1a57500bb857a33443d0d775/; s/c4f876ad6fbc09316f20dee62e51b33bb98097489b2194738987dd50cc1a5c56/803fd9ac8257ccc709624a6d01b8b969668e88ca9889883df46ad8b62371c33b/' $D/zk/host/src/lib.rs
  host/target/release/rescue-bench image-id elfs/seed$s.elf > $D/zk/image-id.hex
  host/target/release/rescue-bench control-ids > $D/zk/allowed-control-ids.hex
  (cd $D/zk/host && env -u RISC0_BUILD_LOCKED cargo update -p risc0-zkvm --precise 3.2.0 2>&1 | grep -c Updating; CARGO_TARGET_DIR=$PWD/../../../eip_target$s cargo build --release --locked 2>&1 | tail -1)
done
