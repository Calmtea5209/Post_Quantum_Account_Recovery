"""Check seed-variant proofs with the EIP-8425 verifier and test whether they can be replayed or altered.
Usage: tamper_test.py [proof directory] [proof name, default seed] [verifier, default the reference verifier of the draft]"""
import subprocess
from pathlib import Path
import sys
z = Path(__file__).resolve().parent; D = z / (sys.argv[1] if len(sys.argv) > 1 else "proofs"); NAME = sys.argv[2] if len(sys.argv) > 2 else "seed"
P = z / (sys.argv[3] if len(sys.argv) > 3 else "eip/zk/host/target/release/eip8425")
j = (D / f"{NAME}.journal").read_bytes(); assert len(j) == 84
req = (1).to_bytes(32, "big") + j[:20] + (0).to_bytes(8, "big") + bytes.fromhex("11" * 20) + j[20:52]
def check(name, r, seal=D / f"{NAME}.seal"):
    f = D / "_req.bin"; f.write_bytes(r)
    x = subprocess.run([P, "verify", f, seal], capture_output=True, text=True)
    print(f"{name:<28} {'accepted' if x.returncode == 0 else 'rejected'}  exit={x.returncode} {x.stderr.strip()}")
check("original request", req)
for name, i in (("chain ID 1 -> 0", 31), ("account changed", 51), ("nonce 0 -> 1", 59), ("delegate changed", 79), ("authorization tag changed", 111)):
    b = bytearray(req); b[i] ^= 1; check(name, bytes(b))
s = bytearray((D / f"{NAME}.seal").read_bytes()); s[len(s) // 2] ^= 1
f = D / "_seal.bin"; f.write_bytes(s); check("one proof bit flipped", req, f)
for n in ("_req.bin", "_seal.bin"):
    (D / n).unlink(missing_ok=True)
