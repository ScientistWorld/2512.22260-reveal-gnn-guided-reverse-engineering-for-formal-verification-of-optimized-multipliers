"""Artifact-based evaluator for ReVEAL-style architecture inference outputs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from collections import defaultdict
from statistics import mean
from typing import Dict, Iterable, List, Tuple


def _read_jsonl(path: Path) -> List[Dict]:
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def _metrics(rows: List[Dict]) -> Dict[str, float]:
    if not rows:
        return {
            "ppg_top1_accuracy": 0.0,
            "ppa_top1_accuracy": 0.0,
            "fsa_top1_accuracy": 0.0,
            "fsa_top2_accuracy": 0.0,
            "fsa_top3_accuracy": 0.0,
            "fsa_mean_reciprocal_rank": 0.0,
            "architecture_top1_accuracy": 0.0,
            "architecture_group_macro_accuracy": 0.0,
            "template_verification_success": 0.0,
            "worst_optimize_template_success": 0.0,
            "evaluated_cases": 0.0,
        }

    def template_success(row: Dict) -> bool:
        return (
            row["pred_ppg"] == row["true_ppg"]
            and row["pred_ppa"] == row["true_ppa"]
            and row["true_fsa"] in row["pred_fsa_top3"][:3]
        )

    def architecture_success(row: Dict) -> bool:
        return row["pred_ppg"] == row["true_ppg"] and row["pred_ppa"] == row["true_ppa"] and row["pred_fsa"] == row["true_fsa"]

    def reciprocal_rank(row: Dict) -> float:
        for idx, pred in enumerate(row["pred_fsa_top3"][:3], start=1):
            if pred == row["true_fsa"]:
                return 1.0 / idx
        return 0.0

    def grouped_mean(key_fields: Tuple[str, ...], score_fn) -> float:
        groups: Dict[Tuple, List[float]] = defaultdict(list)
        for row in rows:
            key = tuple(row[field] for field in key_fields)
            groups[key].append(1.0 if score_fn(row) else 0.0)
        return mean(mean(values) for values in groups.values()) if groups else 0.0

    optimize_groups: Dict[str, List[float]] = defaultdict(list)
    for row in rows:
        optimize_groups[row["optimize"]].append(1.0 if template_success(row) else 0.0)

    return {
        "ppg_top1_accuracy": mean(1.0 if r["pred_ppg"] == r["true_ppg"] else 0.0 for r in rows),
        "ppa_top1_accuracy": mean(1.0 if r["pred_ppa"] == r["true_ppa"] else 0.0 for r in rows),
        "fsa_top1_accuracy": mean(1.0 if r["pred_fsa"] == r["true_fsa"] else 0.0 for r in rows),
        "fsa_top2_accuracy": mean(1.0 if r["true_fsa"] in r["pred_fsa_top3"][:2] else 0.0 for r in rows),
        "fsa_top3_accuracy": mean(1.0 if r["true_fsa"] in r["pred_fsa_top3"][:3] else 0.0 for r in rows),
        "fsa_mean_reciprocal_rank": mean(reciprocal_rank(r) for r in rows),
        "architecture_top1_accuracy": mean(1.0 if architecture_success(r) else 0.0 for r in rows),
        "architecture_group_macro_accuracy": mean(
            grouped_mean((field,), architecture_success) for field in ("width", "optimize", "true_ppg", "true_ppa")
        ),
        "template_verification_success": mean(1.0 if template_success(r) else 0.0 for r in rows),
        "worst_optimize_template_success": min(mean(values) for values in optimize_groups.values()) if optimize_groups else 0.0,
        "evaluated_cases": float(len(rows)),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", default="results")
    ap.add_argument("--output", default="scoring/scores.json")
    args = ap.parse_args()
    root = Path(args.results_root)
    experiments: Dict[str, Dict] = {
        "architecture_inference_accuracy": {"results": {}},
        "verification_proxy": {"results": {}},
    }
    ablation_diagnostics: Dict[str, Dict[str, float]] = {}
    mapping = {
        "reveal": "reveal",
        "baseline_full_graph": "full_graph_baseline",
        "reveal_no_cone": "reveal_no_cone_extraction",
        "reveal_no_word_features": "reveal_no_word_features",
    }
    for pred_path in root.glob("*/*predictions.jsonl"):
        run_name = pred_path.parent.name
        method_name = mapping.get(run_name, run_name)
        metrics = _metrics(_read_jsonl(pred_path))
        experiments["architecture_inference_accuracy"]["results"][method_name] = {
            k: metrics[k]
            for k in [
                "ppg_top1_accuracy",
                "ppa_top1_accuracy",
                "fsa_top1_accuracy",
                "fsa_top2_accuracy",
                "fsa_top3_accuracy",
                "fsa_mean_reciprocal_rank",
                "architecture_top1_accuracy",
                "architecture_group_macro_accuracy",
                "evaluated_cases",
            ]
        }
        experiments["verification_proxy"]["results"][method_name] = {
            "template_verification_success": metrics["template_verification_success"],
            "worst_optimize_template_success": metrics["worst_optimize_template_success"],
            "evaluated_cases": metrics["evaluated_cases"],
        }
        if method_name != "reveal":
            ablation_result = {
                "ppa_top1_accuracy": metrics["ppa_top1_accuracy"],
                "fsa_top1_accuracy": metrics["fsa_top1_accuracy"],
                "fsa_top3_accuracy": metrics["fsa_top3_accuracy"],
                "template_verification_success": metrics["template_verification_success"],
                "evaluated_cases": metrics["evaluated_cases"],
            }
            ablation_diagnostics[method_name] = ablation_result
    # Drop empty experiment groups only if no run has produced them.
    experiments = {k: v for k, v in experiments.items() if v["results"]}
    out = {"experiments": experiments}
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    with Path(args.output).open("w") as f:
        json.dump(out, f, indent=2, sort_keys=True)
    diag_path = Path(args.output).parent / "ablation_diagnostics.json"
    with diag_path.open("w") as f:
        json.dump({"results": ablation_diagnostics}, f, indent=2, sort_keys=True)
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
