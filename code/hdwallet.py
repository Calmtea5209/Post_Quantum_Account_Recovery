"""Teaching implementation of BIP-39, BIP-32 and Ethereum addresses using only the Python standard library.

For demonstration only: running time leaks secrets. Do not use with real assets.
"""
import hashlib
import hmac
import unicodedata

# ---------- secp256k1 ----------
P = 2**256 - 2**32 - 977
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
     0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)


def point_add(a, b):
    if a is None:
        return b
    if b is None:
        return a
    if a[0] == b[0]:
        if (a[1] + b[1]) % P == 0:
            return None
        s = 3 * a[0] * a[0] * pow(2 * a[1], -1, P) % P
    else:
        s = (b[1] - a[1]) * pow(b[0] - a[0], -1, P) % P
    x = (s * s - a[0] - b[0]) % P
    return x, (s * (a[0] - x) - a[1]) % P


def point_mul(k, pt=G):
    out = None
    while k:
        if k & 1:
            out = point_add(out, pt)
        pt = point_add(pt, pt)
        k >>= 1
    return out


def compress(pt):
    return bytes([2 + (pt[1] & 1)]) + pt[0].to_bytes(32, "big")


# ---------- Keccak-256 (as used by Ethereum; the padding differs from hashlib.sha3_256) ----------
_RC, _r = [], 1
for _ in range(24):
    c = 0
    for j in range(7):
        if _r & 1:
            c |= 1 << ((1 << j) - 1)
        _r = (_r << 1) ^ (0x171 if _r & 0x80 else 0)
    _RC.append(c)
_M = (1 << 64) - 1


def _rol(v, n):
    n %= 64
    return ((v << n) | (v >> (64 - n))) & _M


def _keccak_f(a):
    for rc in _RC:
        c = [a[x][0] ^ a[x][1] ^ a[x][2] ^ a[x][3] ^ a[x][4] for x in range(5)]
        d = [c[(x - 1) % 5] ^ _rol(c[(x + 1) % 5], 1) for x in range(5)]
        a = [[a[x][y] ^ d[x] for y in range(5)] for x in range(5)]
        x, y, cur = 1, 0, a[1][0]
        for t in range(24):
            x, y = y, (2 * x + 3 * y) % 5
            cur, a[x][y] = a[x][y], _rol(cur, (t + 1) * (t + 2) // 2)
        a = [[a[x][y] ^ (~a[(x + 1) % 5][y] & _M & a[(x + 2) % 5][y])
              for y in range(5)] for x in range(5)]
        a[0][0] ^= rc
    return a


def keccak256(data):
    rate = 136
    msg = bytearray(data) + b"\x01"
    msg += b"\x00" * (-len(msg) % rate)
    msg[-1] |= 0x80
    a = [[0] * 5 for _ in range(5)]
    for off in range(0, len(msg), rate):
        for i in range(rate // 8):
            a[i % 5][i // 5] ^= int.from_bytes(msg[off + 8 * i:off + 8 * i + 8], "little")
        a = _keccak_f(a)
    return b"".join(a[i % 5][i // 5].to_bytes(8, "little") for i in range(4))


# ---------- BIP-39: mnemonic -> seed ----------
def mnemonic_to_seed(words, passphrase=""):
    nfkd = lambda s: unicodedata.normalize("NFKD", s).encode()
    return hashlib.pbkdf2_hmac("sha512", nfkd(words), nfkd("mnemonic" + passphrase), 2048)


# ---------- BIP-32 ----------
H = 0x80000000  # top bit set means hardened


def _hmac512(key, data):
    i = hmac.new(key, data, hashlib.sha512).digest()
    return int.from_bytes(i[:32], "big"), i[32:]


def master(seed):
    k, c = _hmac512(b"Bitcoin seed", seed)
    assert 0 < k < N
    return k, c


def ckd_priv(k, c, i):
    """Derive a child private key. Hardened steps hash the parent private key, normal steps hash the parent public key."""
    head = b"\x00" + k.to_bytes(32, "big") if i & H else compress(point_mul(k))
    il, ci = _hmac512(c, head + i.to_bytes(4, "big"))
    ki = (il + k) % N
    assert il < N and ki
    return ki, ci


def ckd_pub(K, c, i):
    """Derive a child public key from the parent public key; normal steps only."""
    if i & H:
        raise ValueError("a hardened step requires the parent private key")
    il, ci = _hmac512(c, compress(K) + i.to_bytes(4, "big"))
    return point_add(point_mul(il), K), ci


def parse_path(path):
    return [int(p.rstrip("'")) + (H if p.endswith("'") else 0) for p in path.split("/")[1:]]


def derive(seed, path):
    k, c = master(seed)
    for i in parse_path(path):
        k, c = ckd_priv(k, c, i)
    return k, c


# ---------- Ethereum address ----------
def address(pub):
    """Note: the input is the public key only; there is no chain ID."""
    return keccak256(pub[0].to_bytes(32, "big") + pub[1].to_bytes(32, "big"))[12:]


def checksum(addr):
    """EIP-55 mixed-case checksum."""
    h = addr.hex()
    m = keccak256(h.encode()).hex()
    return "0x" + "".join(ch.upper() if int(m[i], 16) >= 8 else ch for i, ch in enumerate(h))


# ---------- Extended key serialization (to check against the official BIP-32 test vectors) ----------
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58decode_check(s):
    n = 0
    for ch in s:
        n = n * 58 + _B58.index(ch)
    raw = n.to_bytes(82, "big")
    body, chk = raw[:-4], raw[-4:]
    assert hashlib.sha256(hashlib.sha256(body).digest()).digest()[:4] == chk
    return body


def parse_extended(s):
    """Return (chain code, 33-byte key field)."""
    b = b58decode_check(s)
    return b[13:45], b[45:78]


# ---------- ECDSA (only used to model a chain that still accepts legacy signatures) ----------
def ecdsa_sign(k, digest):
    z = int.from_bytes(digest, "big")
    ctr = 0
    while True:
        seed = k.to_bytes(32, "big") + digest + bytes([ctr])
        nonce = int.from_bytes(hmac.new(seed, b"demo-nonce", hashlib.sha256).digest(), "big") % N
        r = point_mul(nonce)[0] % N
        s = pow(nonce, -1, N) * (z + r * k) % N
        if r and s:
            return r, s
        ctr += 1


def ecdsa_verify(pub, digest, sig):
    r, s = sig
    if not (0 < r < N and 0 < s < N):
        return False
    z, w = int.from_bytes(digest, "big"), pow(s, -1, N)
    pt = point_add(point_mul(z * w % N), point_mul(r * w % N, pub))
    return pt is not None and pt[0] % N == r
