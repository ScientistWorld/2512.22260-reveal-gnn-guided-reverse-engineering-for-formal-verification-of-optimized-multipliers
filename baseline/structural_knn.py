"""Simple non-learned baseline: nearest training netlist on global statistics.

Each netlist is summarised by width-normalised global statistics of the whole
AIG (size, depth, edge complementation, fan-out, depth profile, output arrival
profile).  A case receives the PPG/PPA of its nearest training netlist with the
same optimization operator, and the FSA labels of its three nearest training
netlists with distinct adders.

Usage: python -m baseline.structural_knn --name structural_knn
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Dict, List

from data.aig import iter_split


def stats(net: Dict) -> List[float]:
    n_pi = net["n_pi"]
    w = n_pi // 2
    ands = net["ands"]
    lev = [0] * (1 + n_pi + len(ands))
    fanout = [0] * len(lev)
    compl = 0
    base = 1 + n_pi
    for k, (a, b) in enumerate(ands):
        lev[base + k] = 1 + max(lev[a >> 1], lev[b >> 1])
        fanout[a >> 1] += 1
        fanout[b >> 1] += 1
        compl += (a & 1) + (b & 1)
    depth = max(lev[o >> 1] for o in net["outputs"])
    and_levels = lev[base:]
    hist = [0.0] * 10
    for v in and_levels:
        hist[min(9, int(10 * v / max(1, depth)))] += 1.0 / max(1, len(and_levels))
    out_arr = [lev[o >> 1] / max(1, depth) for o in net["outputs"]]
    q = sorted(out_arr)
    and_fo = fanout[base:]
    return [
        len(ands) / (4.0 * w * w),
        depth / (2.0 * w),
        math.log(depth),
        compl / max(1, 2 * len(ands)),
        sum(and_fo) / max(1, len(and_fo)),
        max(and_fo) / w,
        sum(1 for f in and_fo if f >= 3) / max(1, len(and_fo)),
        *hist,
        q[len(q) // 4], q[len(q) // 2], q[3 * len(q) // 4],
        sum(out_arr[: len(out_arr) // 2]) / max(1, len(out_arr) // 2),
    ]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="structural_knn")
    ap.add_argument("--results-dir", default="results")
    ap.add_argument("--bench-dir", default=None)
    args = ap.parse_args()
    train = []
    for r in iter_split("train", args.bench_dir):  # streamed; keep labels and statistics only
        net = r.pop("netlist")
        train.append((r, stats(net)))
    dim = len(train[0][1])
    mu = [sum(v[i] for _, v in train) / len(train) for i in range(dim)]
    sd = [math.sqrt(sum((v[i] - mu[i]) ** 2 for _, v in train) / len(train)) + 1e-9 for i in range(dim)]
    z = lambda v: [(v[i] - mu[i]) / sd[i] for i in range(dim)]  # noqa: E731
    lib = [(r, z(v)) for r, v in train]
    out = Path(args.results_dir) / args.name
    out.mkdir(parents=True, exist_ok=True)
    with (out / "predictions.jsonl").open("w") as f:
        for split in ("dev", "test"):
            for rec in iter_split(split, args.bench_dir):
                q = z(stats(rec["netlist"]))
                ranked = sorted(
                    ((sum((a - b) ** 2 for a, b in zip(q, v)), r) for r, v in lib if r["optimize"] == rec["optimize"]),
                    key=lambda t: t[0],
                )
                fsa: List[str] = []
                for _, r in ranked:
                    if r["fsa"] not in fsa:
                        fsa.append(r["fsa"])
                    if len(fsa) == 3:
                        break
                best = ranked[0][1]
                f.write(json.dumps({"case_id": rec["case_id"], "ppg": best["ppg"], "ppa": best["ppa"], "fsa_top3": fsa}) + "\n")
    (out / "run_config.json").write_text(json.dumps(vars(args), indent=2))
    print(f"wrote {out / 'predictions.jsonl'}")


if __name__ == "__main__":
    main()
