"""Artifact-based evaluator for ReVEAL-style architecture inference outputs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import mean
from typing import Dict, Iterable, List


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
            "architecture_top1_accuracy": 0.0,
            "template_verification_success": 0.0,
            "evaluated_cases": 0.0,
        }
    def template_success(row: Dict) -> bool:
        return (
            row["pred_ppg"] == row["true_ppg"]
            and row["pred_ppa"] == row["true_ppa"]
            and row["true_fsa"] in row["pred_fsa_top3"][:3]
        )

    return {
        "ppg_top1_accuracy": mean(1.0 if r["pred_ppg"] == r["true_ppg"] else 0.0 for r in rows),
        "ppa_top1_accuracy": mean(1.0 if r["pred_ppa"] == r["true_ppa"] else 0.0 for r in rows),
        "fsa_top1_accuracy": mean(1.0 if r["pred_fsa"] == r["true_fsa"] else 0.0 for r in rows),
        "fsa_top2_accuracy": mean(1.0 if r["true_fsa"] in r["pred_fsa_top3"][:2] else 0.0 for r in rows),
        "fsa_top3_accuracy": mean(1.0 if r["true_fsa"] in r["pred_fsa_top3"][:3] else 0.0 for r in rows),
        "architecture_top1_accuracy": mean(
            1.0 if (r["pred_ppg"] == r["true_ppg"] and r["pred_ppa"] == r["true_ppa"] and r["pred_fsa"] == r["true_fsa"]) else 0.0
            for r in rows
        ),
        "template_verification_success": mean(1.0 if template_success(r) else 0.0 for r in rows),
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
        "ablation_components": {"results": {}},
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
        if method_name == "reveal":
            experiments["architecture_inference_accuracy"]["results"][method_name] = {
                k: metrics[k]
                for k in [
                    "ppg_top1_accuracy",
                    "ppa_top1_accuracy",
                    "fsa_top1_accuracy",
                    "fsa_top2_accuracy",
                    "fsa_top3_accuracy",
                    "architecture_top1_accuracy",
                    "evaluated_cases",
                ]
            }
            experiments["verification_proxy"]["results"][method_name] = {
                "template_verification_success": metrics["template_verification_success"],
                "evaluated_cases": metrics["evaluated_cases"],
            }
        else:
            ablation_result = {
                "ppa_top1_accuracy": metrics["ppa_top1_accuracy"],
                "fsa_top1_accuracy": metrics["fsa_top1_accuracy"],
                "fsa_top3_accuracy": metrics["fsa_top3_accuracy"],
                "template_verification_success": metrics["template_verification_success"],
                "evaluated_cases": metrics["evaluated_cases"],
            }
            experiments["ablation_components"]["results"][method_name] = ablation_result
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
