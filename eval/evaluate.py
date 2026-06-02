#!/usr/bin/env python3
"""Reusable scorer for multiplier architecture inference artifacts.

The evaluator reads JSON/JSONL artifacts from results/ and writes
scoring/scores.json. It accepts either precomputed metrics or per-case
prediction records. It intentionally imports nothing from method/.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any


STAGES = ("ppg", "ppa", "fsa")
STATUS_SOLVED = {"solved", "sat", "unsat", "equivalent", "inequivalent", "success", "passed"}
STATUS_TIMEOUT = {"to", "timeout", "timed_out"}
STATUS_MEMORYOUT = {"mo", "memoryout", "memory_out", "oom", "out_of_memory"}


def _read_json_or_jsonl(path: Path) -> Any:
    text = path.read_text().strip()
    if not text:
        return None
    if path.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    return json.loads(text)


def _iter_artifacts(results_dir: Path) -> list[tuple[Path, Any]]:
    artifacts: list[tuple[Path, Any]] = []
    if not results_dir.exists():
        return artifacts
    for path in sorted(results_dir.rglob("*")):
        if path.suffix.lower() not in {".json", ".jsonl"} or not path.is_file():
            continue
        try:
            artifacts.append((path, _read_json_or_jsonl(path)))
        except json.JSONDecodeError as exc:
            raise SystemExit(f"Could not parse {path}: {exc}") from exc
    return artifacts


def _as_records(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if not isinstance(data, dict):
        return []
    for key in ("predictions", "records", "cases", "examples", "samples", "results"):
        value = data.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    if any(k in data for k in ("truth", "ground_truth", "label", "pred", "prediction", "status")):
        return [data]
    return []


def _looks_like_metrics(data: Any) -> bool:
    if not isinstance(data, dict):
        return False
    if any(isinstance(v, (int, float)) for v in data.values()):
        return True
    if "experiments" in data or "metrics" in data or "ablation" in data or "ablations" in data:
        return True
    return False


def _flatten_metrics(obj: Any, prefix: str = "") -> dict[str, float]:
    flat: dict[str, float] = {}
    if isinstance(obj, dict):
        for key, value in obj.items():
            name = f"{prefix}_{key}" if prefix else str(key)
            if isinstance(value, bool):
                flat[name] = float(value)
            elif isinstance(value, (int, float)):
                flat[name] = float(value)
            elif isinstance(value, dict):
                flat.update(_flatten_metrics(value, name))
    return flat


def _get_nested(record: dict[str, Any], containers: tuple[str, ...], stage: str) -> Any:
    for container in containers:
        value = record.get(container)
        if isinstance(value, dict) and stage in value:
            return value[stage]
    return None


def _first_present(record: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        if key in record:
            return record[key]
    return None


def _truth(record: dict[str, Any], stage: str) -> Any:
    direct = _first_present(
        record,
        (
            f"true_{stage}",
            f"{stage}_true",
            f"label_{stage}",
            f"{stage}_label",
            f"gold_{stage}",
            f"gt_{stage}",
        ),
    )
    if direct is not None:
        return direct
    return _get_nested(record, ("truth", "ground_truth", "labels", "label", "gold", "gt"), stage)


def _prediction_list(record: dict[str, Any], stage: str) -> list[Any]:
    value = _first_present(
        record,
        (
            f"pred_{stage}",
            f"{stage}_pred",
            f"prediction_{stage}",
            f"{stage}_prediction",
            f"{stage}_topk",
            f"topk_{stage}",
            f"{stage}_top3",
        ),
    )
    if value is None:
        value = _get_nested(record, ("pred", "prediction", "predictions", "topk", "top_k"), stage)
    if isinstance(value, list):
        return value
    return [] if value is None else [value]


def _template_truth(record: dict[str, Any]) -> Any:
    return _first_present(
        record,
        (
            "true_template",
            "template_true",
            "ground_truth_template",
            "gt_template",
            "label_template",
            "true_architecture",
            "ground_truth_architecture",
            "gt_architecture",
        ),
    )


def _template_predictions(record: dict[str, Any]) -> list[Any]:
    value = _first_present(
        record,
        (
            "pred_template",
            "template_pred",
            "predicted_template",
            "template_prediction",
            "template_topk",
            "topk_template",
            "pred_architecture",
            "predicted_architecture",
            "architecture_topk",
        ),
    )
    if isinstance(value, list):
        return value
    return [] if value is None else [value]


def _eq(a: Any, b: Any) -> bool:
    return str(a).strip().lower() == str(b).strip().lower()


def _mean(flags: list[bool]) -> float:
    return sum(1 for flag in flags if flag) / len(flags) if flags else 0.0


def _collect_prediction_metrics(records: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    stage_hits: dict[str, list[bool]] = {stage: [] for stage in STAGES}
    fsa_top2: list[bool] = []
    fsa_top3: list[bool] = []
    template_top1: list[bool] = []
    template_top3: list[bool] = []
    exact_arch: list[bool] = []

    solved: list[bool] = []
    timeouts: list[bool] = []
    memoryouts: list[bool] = []
    template_equiv: list[bool] = []
    non_equiv_detected: list[bool] = []
    runtimes: list[float] = []
    memory_mb: list[float] = []

    for record in records:
        per_stage_known = True
        per_stage_correct = True
        for stage in STAGES:
            truth = _truth(record, stage)
            preds = _prediction_list(record, stage)
            if truth is None or not preds:
                per_stage_known = False
                continue
            hit = _eq(preds[0], truth)
            stage_hits[stage].append(hit)
            per_stage_correct = per_stage_correct and hit
            if stage == "fsa":
                fsa_top2.append(any(_eq(pred, truth) for pred in preds[:2]))
                fsa_top3.append(any(_eq(pred, truth) for pred in preds[:3]))
        if per_stage_known:
            exact_arch.append(per_stage_correct)

        true_template = _template_truth(record)
        pred_templates = _template_predictions(record)
        if true_template is not None and pred_templates:
            template_top1.append(_eq(pred_templates[0], true_template))
            template_top3.append(any(_eq(pred, true_template) for pred in pred_templates[:3]))

        status = _first_present(record, ("status", "result", "solver_status", "verification_status"))
        if status is not None:
            normalized = str(status).strip().lower()
            solved.append(normalized in STATUS_SOLVED)
            timeouts.append(normalized in STATUS_TIMEOUT)
            memoryouts.append(normalized in STATUS_MEMORYOUT)

        equiv = _first_present(
            record,
            ("template_equivalent", "equivalent", "cec_equivalent", "verification_success", "solved"),
        )
        if isinstance(equiv, bool):
            template_equiv.append(equiv)
        elif isinstance(equiv, (int, float)):
            template_equiv.append(bool(equiv))
        elif isinstance(equiv, str):
            template_equiv.append(equiv.strip().lower() in STATUS_SOLVED)

        buggy = _first_present(record, ("buggy", "is_buggy", "known_buggy", "non_equivalent"))
        detected = _first_present(record, ("detected", "bug_detected", "non_equivalence_detected"))
        if buggy in (True, 1) and detected is not None:
            non_equiv_detected.append(bool(detected))

        runtime = _first_present(record, ("runtime_s", "time_s", "seconds", "wall_time_s"))
        if isinstance(runtime, (int, float)):
            runtimes.append(float(runtime))
        mem = _first_present(record, ("memory_mb", "peak_memory_mb", "mem_mb", "rss_mb"))
        if isinstance(mem, (int, float)):
            memory_mb.append(float(mem))

    experiments: dict[str, dict[str, float]] = {}
    architecture = {}
    for stage in STAGES:
        if stage_hits[stage]:
            architecture[f"{stage}_top1_accuracy"] = _mean(stage_hits[stage])
    if fsa_top2:
        architecture["fsa_top2_accuracy"] = _mean(fsa_top2)
    if fsa_top3:
        architecture["fsa_top3_accuracy"] = _mean(fsa_top3)
    if template_top1:
        architecture["template_top1_accuracy"] = _mean(template_top1)
    if template_top3:
        architecture["template_top3_accuracy"] = _mean(template_top3)
    if exact_arch:
        architecture["architecture_exact_accuracy"] = _mean(exact_arch)
    if architecture:
        experiments["architecture_inference"] = architecture

    verification = {}
    if solved:
        verification["solved_rate"] = _mean(solved)
    if template_equiv:
        verification["template_equivalence_success_rate"] = _mean(template_equiv)
    if timeouts:
        verification["timeout_rate"] = _mean(timeouts)
    if memoryouts:
        verification["memoryout_rate"] = _mean(memoryouts)
    if non_equiv_detected:
        verification["non_equivalence_detection_rate"] = _mean(non_equiv_detected)
    if runtimes:
        verification["avg_runtime_s"] = sum(runtimes) / len(runtimes)
    if memory_mb:
        verification["avg_peak_memory_mb"] = sum(memory_mb) / len(memory_mb)
    if verification:
        experiments["verification_success"] = verification

    return experiments


def _merge_metric_artifact(data: dict[str, Any], out: dict[str, dict[str, float]]) -> None:
    source = data.get("metrics") if isinstance(data.get("metrics"), dict) else data
    if "experiments" in data and isinstance(data["experiments"], dict):
        for exp_name, exp_data in data["experiments"].items():
            if isinstance(exp_data, dict):
                metrics_source = exp_data.get("metrics", exp_data.get("results", exp_data))
                flat = _flatten_metrics(metrics_source)
                if flat:
                    out[exp_name].update(flat)
        return

    architecture_keys = {
        "ppg_top1_accuracy",
        "ppa_top1_accuracy",
        "fsa_top1_accuracy",
        "fsa_top2_accuracy",
        "fsa_top3_accuracy",
        "template_top1_accuracy",
        "template_top3_accuracy",
        "architecture_exact_accuracy",
    }
    verification_keys = {
        "solved_rate",
        "template_equivalence_success_rate",
        "timeout_rate",
        "memoryout_rate",
        "non_equivalence_detection_rate",
        "avg_runtime_s",
        "avg_peak_memory_mb",
    }

    flat = _flatten_metrics(source)
    for key, value in flat.items():
        if key in architecture_keys:
            out["architecture_inference"][key] = value
        elif key in verification_keys:
            out["verification_success"][key] = value
        elif key.startswith(("ablation_", "ablations_")):
            out["ablation_metrics"][key.removeprefix("ablation_").removeprefix("ablations_")] = value

    for key in ("ablation", "ablations"):
        if isinstance(data.get(key), dict):
            out["ablation_metrics"].update(_flatten_metrics(data[key]))


def evaluate(results_dir: Path, output_path: Path, method_name: str) -> dict[str, Any]:
    merged: dict[str, dict[str, float]] = defaultdict(dict)
    records: list[dict[str, Any]] = []

    for _, artifact in _iter_artifacts(results_dir):
        records.extend(_as_records(artifact))
        if _looks_like_metrics(artifact):
            _merge_metric_artifact(artifact, merged)

    for exp_name, metrics in _collect_prediction_metrics(records).items():
        merged[exp_name].update(metrics)

    experiments = {
        exp_name: {"results": {method_name: metrics}}
        for exp_name, metrics in sorted(merged.items())
        if metrics
    }
    if not experiments:
        raise SystemExit(f"No scorable JSON/JSONL artifacts found in {results_dir}")

    scores = {"experiments": experiments}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(scores, indent=2, sort_keys=True) + "\n")
    return scores


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=Path("results"))
    parser.add_argument("--output", type=Path, default=Path("scoring/scores.json"))
    parser.add_argument("--method-name", default="reproduced")
    args = parser.parse_args()

    evaluate(args.results_dir, args.output, args.method_name)


if __name__ == "__main__":
    main()
