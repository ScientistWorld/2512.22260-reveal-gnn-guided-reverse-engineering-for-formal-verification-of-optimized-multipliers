"""Rank-style Δ (reference.json weights × |coef| × improvement) of every hardening
run against the reference (results/reveal) on the hidden test, with a paired
bootstrap over hidden cases (resampled within (width, operator) groups)."""
import json, random, statistics as st
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
ans = json.loads((ROOT / "eval/test/test_answers.json").read_text())
cfg = json.loads((ROOT / "scoring/reference.json").read_text())["experiments"]
ids = sorted(ans)
largest = max(a["width"] for a in ans.values())
groups = defaultdict(list)
for i, c in enumerate(ids):
    groups[(ans[c]["width"], ans[c]["optimize"])].append(i)

def per_case(path):
    p = {}
    for line in Path(path).read_text().splitlines():
        r = json.loads(line)
        if r["case_id"] in ans:
            p[r["case_id"]] = r
    rows = []
    for c in ids:
        a, r = ans[c], p.get(c)
        if r is None:
            rows.append((0.0, 0.0, 0.0)); continue
        ok = r["ppg"] == a["ppg"] and r["ppa"] == a["ppa"]
        rank = r["fsa_top3"].index(a["fsa"]) + 1 if a["fsa"] in r["fsa_top3"] else 0
        rows.append((float(ok and rank == 1), 1.0 / rank if rank else 0.0, float(ok and rank > 0)))
    return rows

def metrics(rows, sample):
    arch = [rows[i][0] for i in sample]; rr = [rows[i][1] for i in sample]; tm = [rows[i][2] for i in sample]
    lw = [rows[i][0] for i in sample if ans[ids[i]]["width"] == largest]
    gt = defaultdict(list)
    for i in sample:
        gt[(ans[ids[i]]["width"], ans[ids[i]]["optimize"])].append(rows[i][2])
    return {"architecture_top1_accuracy": st.mean(arch), "fsa_mean_reciprocal_rank": st.mean(rr),
            "largest_width_architecture_accuracy": st.mean(lw), "template_verification_success": st.mean(tm),
            "worst_group_template_success": min(st.mean(v) for v in gt.values())}

def delta(m, r):
    return sum(c["weight"] * abs(md["coefficient"]) * (m[k] - r[k]) for c in cfg.values() for k, md in c["metrics"].items())

runs = {d.name: d / "predictions.jsonl" for base in (ROOT / "results", ROOT / "redteam/hardening/runs") for d in sorted(base.iterdir()) if (d / "predictions.jsonl").exists()}
pc = {k: per_case(v) for k, v in runs.items()}
ref = pc["reveal"]
full = list(range(len(ids)))
rng = random.Random(0)
boots = []
for _ in range(400):
    s = [rng.choice(g) for g in groups.values() for _ in g]
    boots.append(s)
out = {}
print(f"{'run':34s}  delta   (boot se)  z")
for k, rows in pc.items():
    d = delta(metrics(rows, full), metrics(ref, full))
    bs = [delta(metrics(rows, s), metrics(ref, s)) for s in boots]
    se = st.pstdev(bs)
    out[k] = {"delta": round(d, 4), "boot_se": round(se, 4)}
    print(f"{k:34s} {d:+.3f}  ({se:.3f})  {d / se if se else 0:+.1f}")
(ROOT / "redteam/hardening/rank_delta.json").write_text(json.dumps(out, indent=1))
