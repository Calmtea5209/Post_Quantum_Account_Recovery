# Tool paths. Download URLs and hashes are in eip/zk/guest/Dockerfile; unpack into bin/ and risc0/toolchains/
Z=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
[ -d "$Z/../../cargo_home" ] && export CARGO_HOME=$(cd "$Z/../../cargo_home" && pwd)
[ -d "$HOME/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin" ] && PATH=$HOME/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin:$PATH
export RISC0_HOME=$Z/risc0 RISC0_BUILD_LOCKED=1 PATH=$Z/bin:$PATH
export RISC0_SERVER_PATH=$Z/bin/r0vm RAYON_NUM_THREADS=16
# cargo risczero bake drops CARGO_HOME and falls back to $HOME/.cargo; use this directory as HOME for guest builds to keep the real one clean
if [ -n "${CARGO_HOME:-}" ]; then BAKE_HOME=$Z/.bake-home; mkdir -p "$BAKE_HOME"; ln -sfn "$CARGO_HOME" "$BAKE_HOME/.cargo"; else BAKE_HOME=$HOME; fi
export BAKE_HOME
