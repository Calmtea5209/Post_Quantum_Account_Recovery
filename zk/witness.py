"""Generate the witnesses for the three variants. The seed is a public test mnemonic, not a real wallet."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "code"))
import hdwallet as w

MNEMONIC = "test test test test test test test test test test test junk"
seed = w.mnemonic_to_seed(MNEMONIC)
context = (1).to_bytes(32, "big") + (0).to_bytes(8, "big") + bytes.fromhex("11" * 20)
path = "m/44'/60'/0'/0/0"
idx = w.parse_path(path)
out = Path(__file__).resolve().parent / "witness"
out.mkdir(exist_ok=True)
(out / "seed.bin").write_bytes(bytes([len(seed), len(idx)]) + seed + b"".join(i.to_bytes(4, "big") for i in idx) + context)
k, c = w.derive(seed, "m/44'/60'")
step = k.to_bytes(32, "big") + c + (0 | w.H).to_bytes(4, "big") + context
(out / "xpub.bin").write_bytes(step)
(out / "xpriv.bin").write_bytes(step)
# Test vector from EIP-8425, used to confirm that the same program is reproduced
s = bytes(range(16)); p = w.parse_path("m/0'/1")
(out / "eipvec.bin").write_bytes(bytes([16, 2]) + s + b"".join(i.to_bytes(4, "big") for i in p) + context)
ck, cc = w.derive(seed, "m/44'/60'/0'")
leaf, _ = w.derive(seed, path)
(out / "expected.txt").write_text("\n".join([
    "seed  " + w.address(w.point_mul(leaf)).hex(),
    "xpub  " + w.compress(w.point_mul(ck)).hex() + cc.hex(),
    "xpriv " + ck.to_bytes(32, "big").hex() + cc.hex()]) + "\n")
print((out / "expected.txt").read_text())
