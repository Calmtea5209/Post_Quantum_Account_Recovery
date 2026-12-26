"""Sample senders of Ethereum mainnet transactions from the last 90 days and check whether the same address has also been used on other EVM chains.

nonce > 0 almost always means that the same key was used on that chain; see analyze.py for the exception (OP Stack deposits). Reads public data only.
Usage: python3 sample.py (writes raw.json)
"""
import json, random, sys, time, urllib.request

RPC = {
    "Ethereum": "https://ethereum-rpc.publicnode.com",
    "Base": "https://base-rpc.publicnode.com",
    "BNB Chain": "https://bsc-rpc.publicnode.com",
    "Arbitrum": "https://arbitrum-one-rpc.publicnode.com",
    "Optimism": "https://optimism-rpc.publicnode.com",
}
SEED, N_BLOCKS, PER_BLOCK, WINDOW = 20261223, 120, 20, 90 * 7200


def call(url, reqs, tries=6):
    body = json.dumps([{"jsonrpc": "2.0", "id": i, "method": m, "params": p}
                       for i, (m, p) in enumerate(reqs)]).encode()
    for t in range(tries):
        try:
            r = urllib.request.Request(url, body, {"content-type": "application/json",
                                                   "user-agent": "course-project-sampler"})
            out = json.load(urllib.request.urlopen(r, timeout=40))
            got = {o["id"]: o["result"] for o in out if "result" in o}
            if len(got) == len(reqs):
                return [got[i] for i in range(len(reqs))]
        except Exception as e:
            print("retry", url, type(e).__name__, file=sys.stderr)
        time.sleep(2 * (t + 1))
    raise RuntimeError(url)


rng = random.Random(SEED)
head = int(call(RPC["Ethereum"], [("eth_blockNumber", [])])[0], 16) - 64
blocks = sorted(rng.sample(range(head - WINDOW, head), N_BLOCKS))
senders, seen = [], set()
for b in blocks:
    blk = call(RPC["Ethereum"], [("eth_getBlockByNumber", [hex(b), True])])[0]
    pool = sorted({t["from"] for t in blk["transactions"]} - seen)
    pick = rng.sample(pool, min(PER_BLOCK, len(pool)))
    seen.update(pick); senders += pick
    time.sleep(0.25)
print(len(blocks), "blocks", blocks[0], blocks[-1], len(senders), "senders", flush=True)

nonce = {}
for name, url in RPC.items():
    vals = []
    for i in range(0, len(senders), 40):
        vals += [int(v, 16) for v in call(url, [("eth_getTransactionCount", [a, "latest"])
                                                for a in senders[i:i + 40]])]
        time.sleep(0.25)
    nonce[name] = vals
    print(name, sum(v > 0 for v in vals), "/", len(vals), flush=True)
json.dump({"seed": SEED, "blocks": blocks, "utc": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()),
           "senders": senders, "nonce": nonce}, open("raw.json", "w"))
