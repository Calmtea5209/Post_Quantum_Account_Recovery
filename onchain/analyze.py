"""Compute proportions and 95% confidence intervals from raw.json (block-level bootstrap)."""
import json, random
d = json.load(open("raw.json"))
S, N = d["senders"], d["nonce"]
other = [c for c in N if c != "Ethereum"]
n = len(S); assert n % 20 == 0
blocks = [range(i, i + 20) for i in range(0, n, 20)]
rng = random.Random(1)


def ci(flag, sel=None):
    tot = lambda ids: (sum(flag[i] for i in ids), len(ids))
    k = sum(flag)
    est = []
    for _ in range(5000):
        ids = [i for b in rng.choices(blocks, k=len(blocks)) for i in b]
        est.append(sum(flag[i] for i in ids) / len(ids))
    est.sort()
    return {"k": k, "n": n, "p": k / n, "lo": est[125], "hi": est[4874]}


out = {"n": n, "blocks": [d["blocks"][0], d["blocks"][-1], len(d["blocks"])], "utc": d["utc"], "seed": d["seed"]}
out["chains"] = {c: ci([v > 0 for v in N[c]]) for c in other}
cnt = [sum(N[c][i] > 0 for c in other) for i in range(n)]
out["any"] = ci([c > 0 for c in cnt])
out["count_hist"] = {k: cnt.count(k) for k in range(5)}
# Group by mainnet activity to check whether bots or exchanges alone drive the result
grp = {"1–9": (1, 9), "10–99": (10, 99), "100–999": (100, 999), "≥1000": (1000, 10**12)}
out["by_activity"] = {}
for g, (a, b) in grp.items():
    ids = [i for i in range(n) if a <= N["Ethereum"][i] <= b]
    out["by_activity"][g] = {"n": len(ids), "p": sum(cnt[i] > 0 for i in ids) / len(ids)}
if "balance" in d:
    B = d["balance"]
    out["bal_any"] = ci([any(B[c][i] > 0 for c in other) for i in range(n)])
    out["nonce_and_bal_same_chain"] = ci([any(N[c][i] > 0 and B[c][i] > 0 for c in other) for i in range(n)])
# Deposits from mainnet to OP Stack chains (Base, Optimism) raise the nonce without a signature on that chain; exclude both chains for a conservative figure
out["any_excl_op"] = ci([any(N[c][i] > 0 for c in ("BNB Chain", "Arbitrum")) for i in range(n)])
# Distribution of native token balances on chains with recorded use (excludes ERC-20 and other tokens)
if "balance" in d:
    out["native_balance"] = {}
    for c in other:
        v = sorted(B[c][i] / 1e18 for i in range(n) if N[c][i] > 0)
        out["native_balance"][c] = {"n": len(v), "median": v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2,
                                    "p90": v[int(0.9 * len(v))], "share_ge_0.1": sum(x >= 0.1 for x in v) / len(v)}
    out["any_ge_0.1"] = ci([any(N[c][i] > 0 and B[c][i] >= 10**17 for c in other) for i in range(n)])
json.dump(out, open("summary.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))
