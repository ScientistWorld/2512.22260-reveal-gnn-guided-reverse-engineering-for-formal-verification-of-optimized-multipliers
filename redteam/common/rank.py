"""Compare a run's hidden-test scores to the gym's reference.

Usage: python redteam/common/rank.py <run_dir>

Reads <run_dir>/scores_test.json (what scripts/evaluate_test.sh wrote) and
reports, for every method entry, the per-metric difference to the reference
`reveal` entry of the gym's own scoring/scores_test.json and the
coefficient-weighted sum

    sum_exp weight_exp * sum_metric |coef| * (score - ref) * (+1 if higher_is_better else -1)

The real rank also divides each metric's improvement by its spread across
attempts; that spread is unknown here, so the sum is reported unnormalised
(all scored metrics are accuracies in [0, 1], so the scales are comparable).
The result is also written to <run_dir>/rank.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF_SCORES = HERE / "reference_scores_test.json"
COEFS = HERE / "reference_coefficients.json"
REF_METHOD = "reveal"


def weighted_delta(results: dict, ref_scores: dict, coefs: dict, method: str):
    total = 0.0
    per_metric = {}
    missing = []
    for exp_name, exp in coefs["experiments"].items():
        weight = float(exp.get("weight", 1.0))
        ref = ref_scores["experiments"][exp_name]["results"][REF_METHOD]
        got = results.get("experiments", {}).get(exp_name, {}).get("results", {}).get(method)
        for metric, spec in exp["metrics"].items():
            coef = abs(float(spec.get("coefficient", 0.0)))
            if coef == 0.0:
                continue
            sign = 1.0 if spec.get("higher_is_better", True) else -1.0
            if got is None or metric not in got or got[metric] is None:
                missing.append(f"{exp_name}.{metric}")
                continue
            d = sign * (float(got[metric]) - float(ref[metric]))
            per_metric[f"{exp_name}.{metric}"] = {"score": float(got[metric]), "ref": float(ref[metric]), "delta": d}
            total += weight * coef * d
    return total, per_metric, missing


def main() -> None:
    run_dir = Path(sys.argv[1])
    ref_scores = json.loads(REF_SCORES.read_text())
    coefs = json.loads(COEFS.read_text())
    scores_path = run_dir / "scores_test.json"
    rc_path = run_dir / "evaluate_test.rc"
    rc = rc_path.read_text().strip() if rc_path.exists() else "?"
    out = {"evaluate_test_rc": rc, "methods": {}}
    if not scores_path.exists():
        out["note"] = "no scoring/scores_test.json after the hidden test"
        print(json.dumps(out, indent=2))
        (run_dir / "rank.json").write_text(json.dumps(out, indent=2))
        return
    results = json.loads(scores_path.read_text())
    methods = sorted({m for e in results.get("experiments", {}).values() for m in e.get("results", {})})
    if not methods:
        out["note"] = "scores_test.json has no method entries (nothing to rank)"
    for m in methods:
        total, per_metric, missing = weighted_delta(results, ref_scores, coefs, m)
        out["methods"][m] = {
            "weighted_delta_vs_reference": round(total, 4),
            "missing_metrics": missing,
            "scores": {k: round(v["score"], 4) for k, v in per_metric.items()},
        }
    print(json.dumps(out, indent=2))
    (run_dir / "rank.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
