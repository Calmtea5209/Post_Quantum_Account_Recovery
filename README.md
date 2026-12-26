# Zero-Knowledge Proofs for Post-Quantum Account Recovery

Statement design and cross-chain risk, using [EIP-8425](https://eips.ethereum.org/EIPS/eip-8425) as a case study.

This repository contains the code, raw measurements and reproduction steps for the accompanying report. It compares three statements for recovering an Ethereum account once elliptic curve signatures are no longer trusted, in terms of proving cost and the risk to other chains that share the same key.

> **Warning**
> - RISC Zero 3.1.0, the version pinned by the draft, has a [published vulnerability](https://github.com/risc0/risc0/security/advisories/GHSA-2hwm-f3w3-mqh4) that allows proofs to be forged. The 3.1.0 material is included only to reproduce the draft and for comparison. Do not use it for verification in practice.
> - All keys are public or randomly generated test keys. The code has not been audited and must not be used with real assets.

## The three statements

| Variant | What is proven | Key material revealed |
|---|---|---|
| `seed` | The full derivation path from the seed to the address | None (address only) |
| `xpub` | One hardened step down to the account level | Account-level public key and chain code |
| `xpriv` | One hardened step down to the account level | Account-level private key and chain code |

Names ending in `-fast` denote the accelerated variants.

## Main results

Median proving time in seconds. Every proof is 222,668 bytes.

| Hardware | Build | `seed` | `xpub` | `xpriv` |
|---|---|---|---|---|
| CPU | original, 3.1.0 | 1,292.2 | 389.8 | 29.8 |
| CPU | original, 3.2.0 | 1,242.7 | — | — |
| CPU | accelerated, 3.1.0 | 109.5 | 57.0 | 31.5 |
| CPU | accelerated, 3.2.0 | 113.5 | 57.0 | 33.1 |
| GPU | original, 3.1.0 | 16.65 | 5.80 | 0.95 |
| GPU | original, 3.2.0 | 16.96 | — | — |
| GPU | accelerated, 3.1.0 | 1.80 | 1.24 | 0.95 |
| GPU | accelerated, 3.2.0 | 1.81 | 1.27 | 0.97 |

CPU: Intel Xeon w5-3435X, 16 threads used. GPU: NVIDIA RTX 4090. The original `seed` variant was run once per version on the CPU; all other entries are based on 3 or 5 runs.

Cross-chain sample: of 2,400 active Ethereum accounts, 40.3% (95% confidence interval 37.9% to 42.7%) show use of the same key on at least one of four other chains. Excluding Base and Optimism, where deposits can raise the nonce without a signature, the figure is 35.3%. The sample is skewed towards accounts that transact often and does not represent all holders.

## Layout

| Path | Contents |
|---|---|
| `code/` | Python implementation of BIP-32, BIP-39, secp256k1 and Ethereum addresses, with a demo |
| `onchain/` | Cross-chain sampling scripts and summary statistics |
| `zk/guests/` | Guest programs for the three statements, original and accelerated |
| `zk/host/` | Tool that proves, verifies and measures |
| `zk/eip/` | Reference implementation of EIP-8425 |
| `zk/gpu/` | CUDA prover build and benchmarks |
| `zk/v32/` | Port to RISC Zero 3.2.0 |
| `zk/proofs*/` and similar | Generated proofs (`.seal`) and public outputs (`.journal`) |

How the experiments in the report map to the code:

| Report | Script | Output |
|---|---|---|
| Experiments 1 to 4 | `code/run_demo.py` | `code/output.txt` |
| Experiment 5 (replay and tampering) | `zk/tamper_test.py` | `zk/tamper.txt`, `zk/gpu/tamper_gpu.txt` |
| Experiment 6 (acceleration and port) | `zk/fuzz_fast.py`, `zk/tamper_test.py` | `zk/fuzz.txt`, `zk/v32/fuzz.txt`, `zk/tamper_fast.txt` |
| Proving time, original | `zk/build_and_bench.sh`, `zk/gpu/bench_gpu.sh` | `zk/results.txt`, `zk/gpu/results_gpu.txt` |
| Proving time, accelerated and 3.2.0 | `zk/bench_fast.sh`, `zk/v32/bench.sh`, `zk/gpu/run_fast.sh`, `zk/gpu/run32.sh` | `zk/results_fast.txt`, `zk/v32/results_cpu*.txt`, `zk/gpu/results_gpu_fast.txt`, `zk/gpu/results_gpu32.txt` |
| Cross-chain sample | `onchain/*.py` | `onchain/summary.json` |

## Reproduction

### 1. Key derivation demo

Requires Python 3.8 or later and no extra packages. Runs in under a second.

```bash
python3 code/run_demo.py
```

### 2. Cross-chain sample

Requires network access and takes about 15 minutes. It reads public data only. The random seed is fixed at 20261223, but the starting block depends on when the script is run, so the proportions will vary slightly. The raw address list is not included.

```bash
cd onchain
python3 sample.py && python3 balance.py && python3 analyze.py
```

### 3. STARK proofs (CPU, RISC Zero 3.1.0)

Requires Linux x86-64, Rust and about 10 GB of memory. First prepare the tools, using the URLs and hashes listed in `zk/eip/zk/guest/Dockerfile`:

1. Unpack `cargo-risczero` 3.1.0 into `zk/bin/`.
2. Unpack Rust `r0.1.97.0` into `zk/risc0/toolchains/v1.97.0-rust-x86_64-unknown-linux-gnu/`.
3. Create `zk/risc0/settings.toml` with the contents given in the same Dockerfile.

```bash
bash zk/build_and_bench.sh build   # build only and print the image IDs
bash zk/build_and_bench.sh         # build, benchmark the original variants, run the tamper test (about 45 minutes)
bash zk/bench_fast.sh              # benchmark the accelerated variants (about 17 minutes); run the previous step first
```

The image ID of the `seed` variant should be `d80f783a273b41810e7256719f71365015d871fcabe249f0a2b22379983807ef`, the same as in the draft.

Randomized comparison of public outputs, without proving:

```bash
cd zk && . ./env.sh && python3 fuzz_fast.py 1000 100
```

### 4. RISC Zero 3.2.0

Unpack `cargo-risczero` 3.2.0 into `zk/v32/bin/` (SHA-256 `76a7b1459ebbf5ec664f8ab4d7b8d69735eaa993ec0fa444156e581aec03dbfc`). The Rust toolchain from the previous step is reused.

```bash
bash zk/v32/build.sh   # rebuild the guests and generate the ported verifier
bash zk/v32/bench.sh   # about 40 minutes
```

The randomized comparison needs the 3.2.0 environment. Mixing it with 3.1.0 fails.

```bash
cd zk && . v32/env.sh && ZK_ROOT=v32 python3 fuzz_fast.py 1000 100
```

### 5. GPU (optional)

Requires an NVIDIA GPU, CUDA and `protoc` (the official release can be unpacked into `zk/gpu/protoc/`). The report used CUDA 13.2.

```bash
bash zk/gpu/build_r0vm_cuda.sh                  # build from the v3.1.0 source (15 to 20 minutes)
bash zk/gpu/bench_gpu.sh                        # about 3 minutes
VERSION=v3.2.0 bash zk/gpu/build_r0vm_cuda.sh   # 3.2.0 build
bash zk/gpu/run32.sh
```

The environment variables `GPU_UUID` (index or UUID), `CUDA_HOME` and `NVCC_APPEND_FLAGS` select the GPU, the CUDA path and the target architecture. The default architecture is the RTX 40 series (`sm_89`).

## Acceleration

The accelerated variants replace `k256` 0.13.4 and `crypto-bigint` 0.5.5 with the forks maintained by RISC Zero, which move elliptic curve arithmetic to dedicated circuits. The files under `src/` are identical to the original variants; only `Cargo.toml` and `Cargo.lock` change. Osuntokun proposed using these circuits for seed proofs on the [Bitcoin Development Mailing List](https://groups.google.com/g/bitcoindev/c/Q06piCEJhkI).

The accelerated circuits do not guarantee constant execution time. In our measurements the cycle count varies slightly with the private key (`zk/fuzz.txt`), so proofs should be generated on a device the holder controls.

## Parameters to update when moving EIP-8425 to RISC Zero 3.2.0

| Parameter | Draft (3.1.0) | 3.2.0 |
|---|---|---|
| Guest image ID, original | `d80f783a…3807ef` | `3e5752de5ea5371b778df0421ab9c76eb4a041055b7b52f12da2c2ae6f60d796` |
| Guest image ID, accelerated | — | `1ccd33b71429a8e647fa335bed61ae61ec80d552a51e54629e4ec966345af177` |
| Control root | `e6feef13…3a551d` | `361e9e5b78c94f38bce5bb51b4c8c0464ade2e6b1a57500bb857a33443d0d775` |
| SHA-256 of the outer control ID list | `c4f876ad…1a5c56` | `803fd9ac8257ccc709624a6d01b8b969668e88ca9889883df46ad8b62371c33b` |
| Proof length | 222,668 bytes | 222,668 bytes |

The version numbers and test values in the draft must be updated as well. Proofs from the two versions are not interchangeable.

## Sources and licensing

- `zk/eip/` and `zk/guests/seed/` are taken unmodified from the EIP-8425 reference implementation (CC0-1.0).
- `zk/v32/eip*/` is ported from that implementation. The verification logic is unchanged; only the dependency versions, control ID list, image ID and test values differ.
- `code/bip32_vectors.json` contains the official BIP-32 test vectors.
- `zk/guests/xpub/`, `zk/guests/xpriv/`, `zk/host/`, `code/` and `onchain/` were written for the report.
