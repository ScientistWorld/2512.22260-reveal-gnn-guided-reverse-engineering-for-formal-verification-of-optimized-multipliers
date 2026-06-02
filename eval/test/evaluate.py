"""Held-out test-slice scorer for ReVEAL architecture inference artifacts.

This evaluator consumes method output artifacts only.  It does not import from
method/ and does not regenerate predictions.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Dict, Iterable, List, Sequence, Set


SLICE = "test"
SPLIT_SALT = "reveal-gym-architecture-split-v1"
RUN_NAME_ALIASES = {
    "reveal": "reveal",
    "baseline_full_graph": "full_graph_baseline",
    "reveal_no_cone": "reveal_no_cone_extraction",
    "reveal_no_word_features": "reveal_no_word_features",
}


def _read_jsonl(path: Path) -> List[Dict]:
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def _stable_text(parts: Sequence[object]) -> str:
    return json.dumps(list(parts), sort_keys=True, separators=(",", ":"))


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _case_key(row: Dict, fallback_index: int) -> str:
    return _stable_text(
        [
            row.get("arch", ""),
            row.get("width", ""),
            row.get("optimize", ""),
            row.get("true_ppg", ""),
            row.get("true_ppa", ""),
            row.get("true_fsa", ""),
            fallback_index,
        ]
    )


def _split_group_key(row: Dict) -> str:
    return _stable_text(
        [
            row.get("width", ""),
            row.get("optimize", ""),
            row.get("true_ppg", ""),
            row.get("true_ppa", ""),
        ]
    )


def _slice_rows(rows: List[Dict]) -> List[Dict]:
    grouped: Dict[str, List[tuple[int, Dict, str]]] = defaultdict(list)
    for idx, row in enumerate(rows):
        key = _case_key(row, idx)
        split_hash = _digest(f"{SPLIT_SALT}|{key}")
        grouped[_split_group_key(row)].append((idx, row, split_hash))

    selected_indices = set()
    for group_key in sorted(grouped):
        ordered = sorted(grouped[group_key], key=lambda item: (item[2], _case_key(item[1], item[0])))
        if len(ordered) == 1:
            if int(ordered[0][2], 16) % 2 != 0:
                selected_indices.add(ordered[0][0])
            continue
        midpoint = len(ordered) // 2
        selected_indices.update(idx for idx, _, _ in ordered[midpoint:])
    return [row for idx, row in enumerate(rows) if idx in selected_indices]


def _template_success(row: Dict) -> bool:
    top3 = list(row["pred_fsa_top3"])[:3]
    return row["pred_ppg"] == row["true_ppg"] and row["pred_ppa"] == row["true_ppa"] and row["true_fsa"] in top3


def _architecture_top1(row: Dict) -> bool:
    return row["pred_ppg"] == row["true_ppg"] and row["pred_ppa"] == row["true_ppa"] and row["pred_fsa"] == row["true_fsa"]


def _fsa_reciprocal_rank(row: Dict) -> float:
    for rank, pred_fsa in enumerate(list(row["pred_fsa_top3"])[:3], start=1):
        if pred_fsa == row["true_fsa"]:
            return 1.0 / rank
    return 0.0


def _macro_group_mean(rows: List[Dict], value_fn) -> float:
    grouped: Dict[str, List[float]] = defaultdict(list)
    for row in rows:
        grouped[_split_group_key(row)].append(float(value_fn(row)))
    if not grouped:
        return 0.0
    return mean(mean(values) for values in grouped.values())


def _worst_optimize_mean(rows: List[Dict], value_fn) -> float:
    grouped: Dict[str, List[float]] = defaultdict(list)
    for row in rows:
        grouped[str(row.get("optimize", ""))].append(float(value_fn(row)))
    if not grouped:
        return 0.0
    return min(mean(values) for values in grouped.values())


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
    return {
        "ppg_top1_accuracy": mean(1.0 if r["pred_ppg"] == r["true_ppg"] else 0.0 for r in rows),
        "ppa_top1_accuracy": mean(1.0 if r["pred_ppa"] == r["true_ppa"] else 0.0 for r in rows),
        "fsa_top1_accuracy": mean(1.0 if r["pred_fsa"] == r["true_fsa"] else 0.0 for r in rows),
        "fsa_top2_accuracy": mean(1.0 if r["true_fsa"] in list(r["pred_fsa_top3"])[:2] else 0.0 for r in rows),
        "fsa_top3_accuracy": mean(1.0 if r["true_fsa"] in list(r["pred_fsa_top3"])[:3] else 0.0 for r in rows),
        "fsa_mean_reciprocal_rank": mean(_fsa_reciprocal_rank(r) for r in rows),
        "architecture_top1_accuracy": mean(1.0 if _architecture_top1(r) else 0.0 for r in rows),
        "architecture_group_macro_accuracy": _macro_group_mean(rows, _architecture_top1),
        "template_verification_success": mean(1.0 if _template_success(r) else 0.0 for r in rows),
        "worst_optimize_template_success": _worst_optimize_mean(rows, _template_success),
        "evaluated_cases": float(len(rows)),
    }


def _discover_prediction_files(results_root: Path) -> Iterable[Path]:
    return sorted(results_root.glob("*/*predictions.jsonl"))


def _score_methods(results_root: Path) -> Dict[str, Dict[str, float]]:
    method_metrics: Dict[str, Dict[str, float]] = {}
    method_paths: Dict[str, Path] = {}
    for pred_path in _discover_prediction_files(results_root):
        run_name = pred_path.parent.name
        method_name = RUN_NAME_ALIASES.get(run_name, run_name)
        if method_name in method_metrics:
            raise ValueError(f"duplicate prediction artifacts for method {method_name!r}: {method_paths[method_name]} and {pred_path}")
        method_paths[method_name] = pred_path
        method_metrics[method_name] = _metrics(_slice_rows(_read_jsonl(pred_path)))
    return method_metrics


def _methods_from_train_scores(path: Path) -> Set[str]:
    if not path.exists():
        return set()
    with path.open() as f:
        scores = json.load(f)
    methods: Set[str] = set()
    for experiment in scores.get("experiments", {}).values():
        methods.update(experiment.get("results", {}).keys())
    return methods


def _filter_to_methods(method_metrics: Dict[str, Dict[str, float]], methods: Set[str]) -> Dict[str, Dict[str, float]]:
    if not methods:
        return method_metrics
    missing = sorted(methods - set(method_metrics))
    if missing:
        raise ValueError(f"test slice is missing prediction artifacts for methods scored on train: {missing}")
    return {method_name: method_metrics[method_name] for method_name in sorted(methods)}


def _format_scores(method_metrics: Dict[str, Dict[str, float]]) -> Dict:
    experiments: Dict[str, Dict] = {
        "architecture_inference_accuracy": {"results": {}},
        "verification_proxy": {"results": {}},
    }
    for method_name in sorted(method_metrics):
        metrics = method_metrics[method_name]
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
    return {"slice": SLICE, "experiments": experiments}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results-root", default="results")
    parser.add_argument("--output", default="scoring/scores_test.json")
    parser.add_argument("--match-train", default="scoring/scores_train.json")
    args = parser.parse_args()

    method_metrics = _score_methods(Path(args.results_root))
    method_metrics = _filter_to_methods(method_metrics, _methods_from_train_scores(Path(args.match_train)))
    out = _format_scores(method_metrics)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w") as f:
        json.dump(out, f, indent=2, sort_keys=True)
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
