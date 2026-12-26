"""Compare the public outputs of the accelerated and original variants with the Python implementation on random witnesses, and record whether cycle counts depend on the seed.
Executes the guests without proving. Usage: . ./env.sh && python3 fuzz_fast.py [cases, default 300] [cases for the original variant, default 60]"""
import hashlib, hmac, json, os, random, statistics as st, subprocess, sys
from pathlib import Path
Z = Path(__file__).resolve().parent; sys.path.insert(0, str(Z.parent / "code"))
ROOT = Path(os.environ.get("ZK_ROOT", Z))  # for 3.2.0: ZK_ROOT=v32
import hdwallet as w
N, M = (int(x) for x in (sys.argv[1:] + ["300", "60"][len(sys.argv) - 1:]))
R = random.Random(20261224); rb = lambda n: bytes(R.getrandbits(8) for _ in range(n))

def run(elf, wit):
    x = subprocess.run([ROOT / "host/target/release/rescue-bench", "exec", ROOT / f"elfs/{elf}.elf"],
                       input="\n".join(b.hex() for b in wit), capture_output=True, text=True, check=True)
    r = [l.split() for l in x.stdout.splitlines()]; assert len(r) == len(wit)
    return [int(a[0]) for a in r], [bytes.fromhex(a[2]) for a in r]

def seed_case(seed, idx, ctx):
    k, c = w.master(seed)
    for i in idx: k, c = w.ckd_priv(k, c, i)
    a = w.address(w.point_mul(k)); a = a if isinstance(a, bytes) else bytes.fromhex(a[2:])
    intent = b"EIP-8425/recover/v1" + ctx[:32] + a + ctx[32:]
    tag = hmac.new(seed, intent, hashlib.sha256).digest()
    return bytes([len(seed), len(idx)]) + seed + b"".join(i.to_bytes(4, "big") for i in idx) + ctx, a + tag + w.keccak256(intent + tag)

def step_case(kind):
    pk = R.randrange(1, w.N); c = rb(32); i = R.getrandbits(31) | w.H; ctx = rb(60)
    k, cc = w.ckd_priv(pk, c, i)
    out = w.compress(w.point_mul(k)) if kind == "xpub" else k.to_bytes(32, "big")
    tag = hmac.new(pk.to_bytes(32, "big"), b"rescue-" + kind.encode() + b"/v1" + ctx + out, hashlib.sha256).digest()
    return pk.to_bytes(32, "big") + c + i.to_bytes(4, "big") + ctx, out + cc + ctx + tag

res = {}
cases = [seed_case(rb(R.randrange(16, 65)), [R.getrandbits(32) for _ in range(R.randrange(0, 8))], rb(60)) for _ in range(N)]
_, j = run("seed-fast", [c[0] for c in cases]); res["seed-fast"] = [sum(a == c[1] for a, c in zip(j, cases)), N]
_, j = run("seed", [c[0] for c in cases[:M]]); res["seed"] = [sum(a == c[1] for a, c in zip(j, cases)), M]
for kind in ("xpub", "xpriv"):
    cs = [step_case(kind) for _ in range(N)]
    _, j = run(kind + "-fast", [c[0] for c in cs]); res[kind + "-fast"] = [sum(a == c[1] for a, c in zip(j, cs)), N]
print("Public outputs matching Python [matches, cases]:", res)
# Fix the path and vary only the seed to see whether the cycle count changes
P = w.parse_path("m/44'/60'/0'/0/0"); ctx = rb(60); S = [rb(64) for _ in range(N)]
bits = []
for s in S:
    k, c = w.master(s); b = 0
    for i in P:
        if i < w.H: b += bin(k).count("1")
        k, c = w.ckd_priv(k, c, i)
    bits.append(b + bin(k).count("1"))
for v, n in (("seed-fast", N), ("seed", M)):
    cy, _ = run(v, [seed_case(s, P, ctx)[0] for s in S[:n]])
    r = st.correlation(cy, bits[:n]) if len(set(cy)) > 1 else None
    res[v + "_cycles"] = dict(n=n, min=min(cy), median=st.median(cy), max=max(cy), distinct=len(set(cy)), corr_with_scalar_bits=r)
    print(v, res[v + "_cycles"])
json.dump(res, open(ROOT / "fuzz.json", "w"), indent=1)
