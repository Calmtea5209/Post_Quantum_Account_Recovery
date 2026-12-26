"""Fetch native token balances on the four chains (throttled, 20 addresses per batch)."""
import json, re, time
src = open("sample.py").read().split("rng = random.Random")[0]
exec(src)
d = json.load(open("raw.json")); S = d["senders"]; B = {}
for name, url in RPC.items():
    if name == "Ethereum": continue
    v = []
    for i in range(0, len(S), 20):
        v += [int(x, 16) for x in call(url, [("eth_getBalance", [a, "latest"]) for a in S[i:i+20]], tries=10)]
        time.sleep(0.8)
    B[name] = v; print(name, sum(x > 0 for x in v), flush=True)
d["balance"] = B; json.dump(d, open("raw.json", "w"))
