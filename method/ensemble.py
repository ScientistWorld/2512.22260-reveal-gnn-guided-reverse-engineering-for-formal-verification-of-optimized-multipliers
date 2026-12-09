"""Average the per-case class probabilities of several trained runs.

Usage: python -m method.ensemble --out results/<name> results/<run1> results/<run2> ...
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from method.train import decide


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--learned-ppg", action="store_true")
    ap.add_argument("runs", nargs="+")
    args = ap.parse_args()
    tables = []
    for run in args.runs:
        with (Path(run) / "probs.jsonl").open() as f:
            tables.append({r["case_id"]: r for r in map(json.loads, f)})
    order = list(tables[0])
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "predictions.jsonl").open("w") as pf, (out / "probs.jsonl").open("w") as qf:
        for cid in order:
            rows = [t[cid] for t in tables]
            avg = {"case_id": cid, "ppg_analysis": rows[0]["ppg_analysis"]}
            for key in ("ppg", "ppa", "topology", "non_tree", "tree"):
                avg[key] = [sum(r[key][i] for r in rows) / len(rows) for i in range(len(rows[0][key]))]
            qf.write(json.dumps(avg) + "\n")
            pf.write(json.dumps(decide(avg, not args.learned_ppg)) + "\n")
    (out / "run_config.json").write_text(json.dumps({"ensemble_of": args.runs}, indent=2))
    print(f"wrote {out / 'predictions.jsonl'} from {len(tables)} runs")


if __name__ == "__main__":
    main()
