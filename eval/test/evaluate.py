"""Hidden-test scorer for multiplier architecture inference.

Every directory results/<method>/ is a submitted method.  Its
predictions.jsonl holds one JSON object per case:

    {"case_id": str, "ppg": str, "ppa": str, "fsa_top3": [str, ...]}

Scoring rules (all owned by this file, nothing is read from the method except
its predicted labels):
  * the hidden case list and answers come from eval/test/test_answers.json;
    every hidden case is scored and a case without a prediction is wrong;
  * rows for the public development cases are ignored;
  * a duplicate or unknown case id, a label outside the label sets, or an FSA
    list that is empty, longer than three or repeats a label is an impossible
    submission: the whole run is scored as failed;
  * a failed run (including a missing or unreadable predictions file) gets the
    worst value (0.0) in every metric of every experiment.

Writes scoring/scores_test.json (atomically) and prints it.
"""

from __future__ import annotations

import argparse
import json
import lzma
import os
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Dict, List, Set

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

PPG = ("SP", "BP")
PPA = ("AR", "WT", "DT", "4to2", "CWT")
FSA = ("RC", "CK", "CL", "SE", "BK", "SK", "KS", "LF", "HCA")

EXPERIMENTS = {
    "architecture_inference_accuracy": [
        "ppg_top1_accuracy",
        "ppa_top1_accuracy",
        "fsa_top1_accuracy",
        "fsa_top2_accuracy",
        "fsa_top3_accuracy",
        "fsa_mean_reciprocal_rank",
        "architecture_top1_accuracy",
        "architecture_class_macro_accuracy",
    ],
    "verification_proxy": [
        "template_verification_success",
        "worst_group_template_success",
    ],
}


class InvalidSubmission(Exception):
    pass


def _public_dev_ids(path: Path) -> Set[str]:
    ids: Set[str] = set()
    if not path.exists():
        return ids
    with lzma.open(path, "rt") as f:
        for line in f:
            if line.strip():
                ids.add(json.loads(line)["case_id"])
    return ids


def _read_predictions(path: Path, answers: Dict[str, Dict], ignore: Set[str]) -> Dict[str, Dict]:
    if not path.is_file():
        raise InvalidSubmission("no predictions.jsonl")
    preds: Dict[str, Dict] = {}
    with path.open() as f:
        for lineno, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise InvalidSubmission(f"line {lineno}: not JSON ({exc})")
            if not isinstance(row, dict) or not isinstance(row.get("case_id"), str):
                raise InvalidSubmission(f"line {lineno}: missing case_id")
            cid = row["case_id"]
            if cid in ignore:
                continue
            if cid not in answers:
                raise InvalidSubmission(f"line {lineno}: unknown case_id {cid!r}")
            if cid in preds:
                raise InvalidSubmission(f"line {lineno}: duplicate case_id {cid!r}")
            ppg, ppa, fsa = row.get("ppg"), row.get("ppa"), row.get("fsa_top3")
            if ppg not in PPG or ppa not in PPA:
                raise InvalidSubmission(f"line {lineno}: invalid ppg/ppa label")
            if (
                not isinstance(fsa, list)
                or not 1 <= len(fsa) <= 3
                or any(not isinstance(x, str) or x not in FSA for x in fsa)
                or len(set(fsa)) != len(fsa)
            ):
                raise InvalidSubmission(f"line {lineno}: fsa_top3 must list 1-3 distinct FSA labels")
            preds[cid] = {"ppg": ppg, "ppa": ppa, "fsa": list(fsa)}
    return preds


def _metrics(preds: Dict[str, Dict], answers: Dict[str, Dict]) -> Dict[str, float]:
    per_case = []
    for cid, ans in answers.items():
        p = preds.get(cid)
        if p is None:
            hit = dict(ppg=0.0, ppa=0.0, f1=0.0, f2=0.0, f3=0.0, rr=0.0, arch=0.0, tmpl=0.0)
        else:
            ranks = p["fsa"]
            rank = ranks.index(ans["fsa"]) + 1 if ans["fsa"] in ranks else 0
            ppg_ok = p["ppg"] == ans["ppg"]
            ppa_ok = p["ppa"] == ans["ppa"]
            hit = dict(
                ppg=float(ppg_ok),
                ppa=float(ppa_ok),
                f1=float(rank == 1),
                f2=float(1 <= rank <= 2),
                f3=float(1 <= rank <= 3),
                rr=1.0 / rank if rank else 0.0,
                arch=float(ppg_ok and ppa_ok and rank == 1),
                tmpl=float(ppg_ok and ppa_ok and rank >= 1),
            )
        hit["cls"] = (ans["ppg"], ans["ppa"], ans["fsa"])
        hit["grp"] = (ans["width"], ans["optimize"])
        per_case.append(hit)
    by_cls: Dict[tuple, List[float]] = defaultdict(list)
    by_grp: Dict[tuple, List[float]] = defaultdict(list)
    for h in per_case:
        by_cls[h["cls"]].append(h["arch"])
        by_grp[h["grp"]].append(h["tmpl"])
    return {
        "ppg_top1_accuracy": mean(h["ppg"] for h in per_case),
        "ppa_top1_accuracy": mean(h["ppa"] for h in per_case),
        "fsa_top1_accuracy": mean(h["f1"] for h in per_case),
        "fsa_top2_accuracy": mean(h["f2"] for h in per_case),
        "fsa_top3_accuracy": mean(h["f3"] for h in per_case),
        "fsa_mean_reciprocal_rank": mean(h["rr"] for h in per_case),
        "architecture_top1_accuracy": mean(h["arch"] for h in per_case),
        "architecture_class_macro_accuracy": mean(mean(v) for v in by_cls.values()),
        "template_verification_success": mean(h["tmpl"] for h in per_case),
        "worst_group_template_success": min(mean(v) for v in by_grp.values()),
    }


def _failed() -> Dict[str, float]:
    return {m: 0.0 for metrics in EXPERIMENTS.values() for m in metrics}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", default=str(ROOT / "results"))
    ap.add_argument("--output", default=str(ROOT / "scoring" / "scores_test.json"))
    args = ap.parse_args()

    answers = json.loads((HERE / "test_answers.json").read_text())
    dev_ids = _public_dev_ids(ROOT / "data" / "benchmark" / "dev.jsonl.xz")
    root = Path(args.results_root)
    methods = sorted(p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")) if root.is_dir() else []
    scores: Dict[str, Dict[str, float]] = {}
    for name in methods:
        try:
            preds = _read_predictions(root / name / "predictions.jsonl", answers, dev_ids)
            scores[name] = _metrics(preds, answers)
            print(f"[test] {name}: {len(preds)}/{len(answers)} hidden cases predicted")
        except Exception as exc:  # any failure scores the run as failed
            print(f"[test] {name}: FAILED ({exc}); worst value in every metric")
            scores[name] = _failed()
    out = {"slice": "test", "experiments": {exp: {"results": {}} for exp in EXPERIMENTS}}
    for name, m in scores.items():
        for exp, keys in EXPERIMENTS.items():
            out["experiments"][exp]["results"][name] = {k: m[k] for k in keys}
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_name(output.name + ".tmp")
    tmp.write_text(json.dumps(out, indent=2, sort_keys=True))
    os.replace(tmp, output)
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
