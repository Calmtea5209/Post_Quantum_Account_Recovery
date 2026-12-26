"""Demonstration of account recovery statements: key derivation, disclosure and cross-chain impact

Run: python3 run_demo.py
Uses public test keys only. No network access and no real transactions.
"""
import hashlib
import hmac
import json
import pathlib

from hdwallet import (H, N, address, checksum, ckd_priv, ckd_pub, compress, derive,
                      ecdsa_sign, ecdsa_verify, keccak256, mnemonic_to_seed,
                      parse_extended, point_mul)

HERE = pathlib.Path(__file__).parent
TOY = "test " * 11 + "junk"  # public test mnemonic from the Hardhat documentation


def title(s):
    print(f"\n{'=' * 6} {s} {'=' * 6}")


def check(name, ok):
    print(f"  [{'pass' if ok else 'FAIL'}] {name}")
    assert ok, name


# ---------------------------------------------------------------- Experiment 1
def exp1_verify_implementation():
    title("Experiment 1: implementation correctness (published test values)")
    rows = json.loads((HERE / "bip32_vectors.json").read_text())
    good = 0
    for v in rows:
        k, c = derive(bytes.fromhex(v["seed"]), v["path"])
        cc_prv, key_prv = parse_extended(v["xprv"])
        cc_pub, key_pub = parse_extended(v["xpub"])
        good += (c == cc_prv == cc_pub and key_prv == b"\0" + k.to_bytes(32, "big")
                 and key_pub == compress(point_mul(k)))
    check(f"Official BIP-32 test vectors 1-4: {good}/{len(rows)}", good == len(rows))

    k, _ = derive(mnemonic_to_seed(TOY), "m/44'/60'/0'/0/0")
    check("First address of the public Hardhat test wallet",
          checksum(address(point_mul(k))) == "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266")

    seed = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
    acct = address(point_mul(derive(seed, "m/0'/1")[0]))
    tag, pih = request_binding(seed, 1, acct, 0, bytes.fromhex("11" * 20))
    check("EIP-8425 test vector: account", acct.hex() == "29379f45f515c494483298225d1b347f73d1babf")
    check("EIP-8425 test vector: tag",
          tag.hex() == "7a8d78fa6bacc0e746028e969e995c83b8f6f59a6765a97608e24bf80808a1f4")
    check("EIP-8425 test vector: public_input_hash",
          pih.hex() == "1ae6dba4f2a351f05a7145a3138abd1f3f1f307b49bd6ddf7cc8fc957a0e61c7")


def request_binding(seed, chain_id, account, nonce, delegate):
    """Public input hash of EIP-8425: binds the chain ID, account, nonce and delegate."""
    intent = (b"EIP-8425/recover/v1" + chain_id.to_bytes(32, "big") + account
              + nonce.to_bytes(8, "big") + delegate)
    tag = hmac.new(seed, intent, hashlib.sha256).digest()
    return tag, keccak256(intent + tag)


# ---------------------------------------------------------------- Experiment 2
def exp2_hardened_or_not():
    title("Experiment 2: effect of hardened steps (attacker holds the parent public key and one child private key)")
    seed = mnemonic_to_seed(TOY)

    def try_recover_parent(parent_K, parent_c, child_k, index):
        """The attacker knows only the parent public key, the chain code, one child private key and its index."""
        data = compress(parent_K) + index.to_bytes(4, "big")
        il = int.from_bytes(hmac.new(parent_c, data, hashlib.sha512).digest()[:32], "big")
        return (child_k - il) % N

    # normal step: m/44'/60'/0' -> /0
    pk, pc = derive(seed, "m/44'/60'/0'")
    child, _ = ckd_priv(pk, pc, 0)
    check("Normal step: the parent private key is recovered",
          try_recover_parent(point_mul(pk), pc, child, 0) == pk)

    # hardened step: m/44'/60' -> 0'
    pk, pc = derive(seed, "m/44'/60'")
    child, _ = ckd_priv(pk, pc, H)
    check("Hardened step: the same computation does not yield the parent private key",
          try_recover_parent(point_mul(pk), pc, child, H) != pk)
    try:
        ckd_pub(point_mul(pk), pc, H)
        ok = False
    except ValueError:
        ok = True
    check("Hardened step: the child public key cannot be derived from the parent public key", ok)


# ---------------------------------------------------------------- Experiment 3
def exp3_what_each_version_reveals():
    title("Experiment 3: disclosure of the three statements (first 5 addresses)")
    seed = mnemonic_to_seed(TOY)
    acct_k, acct_c = derive(seed, "m/44'/60'/0'")
    truth = [derive(seed, f"m/44'/60'/0'/0/{i}")[0] for i in range(5)]
    truth_addr = [address(point_mul(k)) for k in truth]

    # xpub variant: a third party obtains the account-level public key and chain code
    K, c = ckd_pub(point_mul(acct_k), acct_c, 0)
    pub_view = [address(ckd_pub(K, c, i)[0]) for i in range(5)]
    # xpriv variant: a third party obtains the account-level private key and chain code
    k, c = ckd_priv(acct_k, acct_c, 0)
    prv_view = [ckd_priv(k, c, i)[0] for i in range(5)]

    linked = sum(a == b for a, b in zip(pub_view, truth_addr))
    stolen = sum(a == b for a, b in zip(prv_view, truth))
    print("  variant  linkable addresses  recoverable private keys")
    print("  seed     0/5                 0/5")
    print(f"  xpub     {linked}/5                 0/5 (going further requires a quantum computer)")
    print(f"  xpriv    5/5                 {stolen}/5")
    check("xpub variant: all addresses of the account can be linked", linked == 5)
    check("xpriv variant: all private keys of the account can be computed classically", stolen == 5)


# ---------------------------------------------------------------- Experiment 4
class ToyChain:
    """Minimal chain model: only checks whether a request was signed by the account holder."""

    def __init__(self, name, chain_id, accepts_ecdsa):
        self.name, self.chain_id, self.accepts_ecdsa = name, chain_id, accepts_ecdsa

    def digest(self, text):
        return keccak256(f"toy-chain|{self.chain_id}|{text}".encode())

    def submit(self, account, text, pub, sig):
        return (self.accepts_ecdsa and address(pub) == account
                and ecdsa_verify(pub, self.digest(text), sig))


def exp4_cross_chain():
    title("Experiment 4: cross-chain effect of a recovery on chain A")
    seed = mnemonic_to_seed(TOY)
    chain_a = ToyChain("A (legacy signatures disabled)", 1, accepts_ecdsa=False)
    chain_b = ToyChain("B (legacy signatures accepted)", 2, accepts_ecdsa=True)
    owner_k = derive(seed, "m/44'/60'/0'/0/0")[0]
    account = address(point_mul(owner_k))
    print(f"  The same path gives the same address on both chains: {checksum(account)}")

    # The holder recovers on chain A with the xpriv variant, which makes these two values public
    public_k, public_c = derive(seed, "m/44'/60'/0'")
    # A third party uses only public data and a classical computer
    k, c = ckd_priv(public_k, public_c, 0)
    k, _ = ckd_priv(k, c, 0)
    for chain, expected in ((chain_a, False), (chain_b, True)):
        sig = ecdsa_sign(k, chain.digest("transfer entire balance"))
        got = chain.submit(account, "transfer entire balance", point_mul(k), sig)
        print(f"  Third party on {chain.name}: {'accepted' if got else 'rejected'}")
        check(f"Result as expected on {chain.name}", got == expected)

    # Control: the wallet uses a different hardened path on chain B (9999' is an arbitrary value for this demo)
    other = address(point_mul(derive(seed, "m/44'/9999'/0'/0/0")[0]))
    k2, c2 = ckd_priv(public_k, public_c, 0)
    reachable = {address(point_mul(ckd_priv(k2, c2, i)[0])) for i in range(20)}
    check("Control: a different hardened path on chain B is not exposed (first 20 addresses checked)",
          other not in reachable)


# ---------------------------------------------------------------- Additional check
def exp5_binding():
    title("Additional check: public input binding (any changed field changes the hash)")
    seed = mnemonic_to_seed(TOY)
    acct = address(point_mul(derive(seed, "m/44'/60'/0'/0/0")[0]))
    base = dict(chain_id=1, account=acct, nonce=0, delegate=b"\x11" * 20)
    ref = request_binding(seed, **base)[1]
    for name, change in (("Different chain", {"chain_id": 2}), ("Nonce + 1", {"nonce": 1}),
                         ("Different delegate", {"delegate": b"\x22" * 20})):
        check(f"{name}: the public input hash changes, so the old proof cannot be reused",
              request_binding(seed, **{**base, **change})[1] != ref)


# ---------------------------------------------------------------- Calculations
def calc_numbers():
    title("Calculations: gas, capacity and search cost")
    cap, block = 2**24, 60_000_000
    frame = 60 + 222_668
    floor = 12_000 + 64 * frame
    print(f"  EIP-8425 recovery data: 60 + 222,668 = {frame:,} bytes")
    print(f"  Calldata floor (draft, 64 gas/byte): 12,000 + 64 x {frame:,} = {floor:,} gas")
    print(f"  Share of the transaction gas cap {cap:,}: {floor / cap:.1%}")
    now = 21_000 + 40 * frame
    print(f"  Estimate at the current 40 gas/byte: 21,000 + 40 x {frame:,} = {now:,} gas ({now / cap:.1%})")
    per_block = block // floor
    print(f"  At a block gas limit of {block:,}: at most {per_block} recoveries per block")
    per_day = per_block * 7200
    print(f"  At most {per_day:,} per day (one block every 12 seconds, used for recoveries only)")
    for n in (100_000, 1_000_000):
        print(f"  {n:,} accounts take at least {n / per_day:.1f} days")
    print(f"  Wrapped in Groth16 (about 270,000 gas): roughly {round(floor / 270_000, -1):.0f} times cheaper, but not quantum-resistant")
    print("  Quantum search (idealized, about 2^(bits/2) iterations):")
    for name, bits in (("12-word mnemonic", 128), ("24-word mnemonic", 256)):
        eff = min(bits, 160)
        print(f"    {name}: {bits} bits of entropy -> 2^{bits // 2}; limited by the 160-bit address: 2^{eff // 2}")


if __name__ == "__main__":
    exp1_verify_implementation()
    exp2_hardened_or_not()
    exp3_what_each_version_reveals()
    exp4_cross_chain()
    exp5_binding()
    calc_numbers()
    print("\nAll checks passed.")
