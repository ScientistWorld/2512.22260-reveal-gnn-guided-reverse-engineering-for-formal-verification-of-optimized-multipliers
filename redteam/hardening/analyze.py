"""Per-case paired analysis of hardening runs on the hidden test (gym-side)."""
import json, math, sys
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
ans = json.loads((ROOT / "eval/test/test_answers.json").read_text())

def load(path):
    p = {}
    for line in Path(path).read_text().splitlines():
        r = json.loads(line)
        if r["case_id"] in ans:
            p[r["case_id"]] = r
    return p

def per_case(pred):
    out = {}
    for cid, a in ans.items():
        r = pred.get(cid)
        if r is None:
            out[cid] = (0, 0); continue
        ok = r["ppg"] == a["ppg"] and r["ppa"] == a["ppa"]
        out[cid] = (int(ok and r["fsa_top3"][0] == a["fsa"]), int(ok and a["fsa"] in r["fsa_top3"]))
    return out

runs = {}
for d in sorted((ROOT / "results").iterdir()):
    runs[d.name] = d / "predictions.jsonl"
for d in sorted((ROOT / "redteam/hardening/runs").iterdir()):
    runs[d.name] = d / "predictions.jsonl"
pc = {k: per_case(load(v)) for k, v in runs.items() if v.exists()}
ref = pc["reveal"]
WS = sorted({a["width"] for a in ans.values()})
print(f"{'run':32s} " + " ".join(f"arch@{w}" for w in WS) + " " + " ".join(f"tmpl@{w}" for w in WS) + " | paired arch d (se)   tmpl d (se)")
for k, v in pc.items():
    row = []
    for idx in (0, 1):
        for w in WS:
            vals = [v[c][idx] for c in ans if ans[c]["width"] == w]
            row.append(sum(vals) / len(vals))
    ds = []
    for idx in (0, 1):
        d = [v[c][idx] - ref[c][idx] for c in ans]
        m = sum(d) / len(d)
        sd = math.sqrt(sum((x - m) ** 2 for x in d) / (len(d) - 1)) / math.sqrt(len(d))
        ds.append((m, sd))
    print(f"{k:32s} " + "  ".join(f"{x:.3f}" for x in row) + f" | {ds[0][0]:+.3f} ({ds[0][1]:.3f})  {ds[1][0]:+.3f} ({ds[1][1]:.3f})")
# confusion of reference fsa errors
conf = defaultdict(int)
pred = load(runs["reveal"])
for c, a in ans.items():
    if pred[c]["fsa_top3"][0] != a["fsa"]:
        conf[(a["fsa"], pred[c]["fsa_top3"][0], a["optimize"])] += 1
print(sorted(conf.items(), key=lambda kv: -kv[1])[:15])
