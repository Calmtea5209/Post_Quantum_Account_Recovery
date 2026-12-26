#!/bin/bash
# Build the CUDA version of r0vm from the RISC Zero source. Set VERSION (default v3.1.0; the patched release is v3.2.0). Needs the CUDA toolkit, g++ and Rust; installs no system packages.
set -euo pipefail
cd "$(dirname "$0")"; . ./env_gpu.sh; unset RISC0_BUILD_LOCKED
VERSION=${VERSION:-v3.1.0}; case $VERSION in v3.1.0) T=;; *) T=-${VERSION#v};; esac; SRC=src$T
[ -d "$SRC" ] || GIT_LFS_SKIP_SMUDGE=1 git clone -q --depth 1 -b "$VERSION" https://github.com/risc0/risc0.git "$SRC"
# Two git-lfs files: download directly and check them against the SHA-256 in the pointer files
for d in recursion-zkrs recursion-control-zkrs; do
  f=$SRC/risc0/circuit/$d/src/zkrs.tar.xz
  grep -aq '^oid sha256:' "$f" && [ "$(stat -c%s "$f")" -lt 1000 ] || continue
  curl -sSfL -o lfs.tmp "https://media.githubusercontent.com/media/risc0/risc0/$VERSION/${f#$SRC/}"
  echo "$(sed -n 's/^oid sha256://p' "$f")  lfs.tmp" | sha256sum -c - && mv lfs.tmp "$f"
done
# The project pins Rust 1.97.1 and denies warnings; newer rustc versions add lints, so cap them at warnings instead of changing the source
# circom-witnesscalc (a dependency of the Groth16 module) needs protoc; if it is not installed, unpack the official release into protoc/
[ -x protoc/bin/protoc ] && export PROTOC=$PWD/protoc/bin/protoc
# If bindgen cannot find the clang builtin headers, use stddef.h from gcc
export BINDGEN_EXTRA_CLANG_ARGS="-I$(gcc -print-file-name=include)"
export RUSTFLAGS="--cap-lints=warn" CARGO_TARGET_DIR=$PWD/target$T
(cd "$SRC" && nice -n 10 cargo build --release --locked -j 16 -p risc0-r0vm --bin r0vm -F cuda,disable-dev-mode)
cp "target$T/release/r0vm" "r0vm-cuda$T" && "./r0vm-cuda$T" --version
