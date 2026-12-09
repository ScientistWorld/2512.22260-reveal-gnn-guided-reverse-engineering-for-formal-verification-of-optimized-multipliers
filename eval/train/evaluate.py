"""Visible development-slice scorer for multiplier architecture inference.

Same interface and rules as the hidden test: every directory results/<method>/
is a method whose predictions.jsonl holds

    {"case_id": str, "ppg": str, "ppa": str, "fsa_top3": [str, ...]}

Development cases and their answers: eval/train/dev_answers.json (public).
Every development case is scored (missing = wrong); rows for the public test
cases are ignored; duplicate / unknown ids or impossible labels fail the run,
and a failed run gets 0.0 in every metric.

Writes scoring/scores_train.json.
"""

from __future__ import annotations

import argparse
import json
import lzma
import os
from collections import defaultdict
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

PPG_SET = {"SP", "BP"}
PPA_SET = {"AR", "WT", "DT", "4to2", "CWT"}
FSA_SET = {"RC", "CK", "CL", "SE", "BK", "SK", "KS", "LF", "HCA"}

ARCH_METRICS = [
    "ppg_top1_accuracy",
    "ppa_top1_accuracy",
    "fsa_top1_accuracy",
    "fsa_top2_accuracy",
    "fsa_top3_accuracy",
    "fsa_mean_reciprocal_rank",
    "architecture_top1_accuracy",
    "architecture_class_macro_accuracy",
]
VERIF_METRICS = ["template_verification_success", "worst_group_template_success"]


class Rejected(Exception):
    pass


def other_split_ids():
    path = ROOT / "data" / "benchmark" / "test.jsonl.xz"
    if not path.exists():
        return set()
    with lzma.open(path, "rt") as f:
        return {json.loads(line)["case_id"] for line in f if line.strip()}


def parse(path, answers, ignore):
    if not path.is_file():
        raise Rejected("no predictions.jsonl")
    got = {}
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            raise Rejected(f"line {n}: not JSON")
        cid = row.get("case_id") if isinstance(row, dict) else None
        if not isinstance(cid, str):
            raise Rejected(f"line {n}: missing case_id")
        if cid in ignore:
            continue
        if cid not in answers:
            raise Rejected(f"line {n}: unknown case_id")
        if cid in got:
            raise Rejected(f"line {n}: duplicate case_id")
        fsa = row.get("fsa_top3")
        ok_fsa = isinstance(fsa, list) and 1 <= len(fsa) <= 3 and all(isinstance(v, str) and v in FSA_SET for v in fsa) and len(set(fsa)) == len(fsa)
        if row.get("ppg") not in PPG_SET or row.get("ppa") not in PPA_SET or not ok_fsa:
            raise Rejected(f"line {n}: invalid labels")
        got[cid] = row
    return got


def score(got, answers):
    acc = defaultdict(list)
    cls = defaultdict(list)
    grp = defaultdict(list)
    for cid, truth in answers.items():
        row = got.get(cid)
        if row is None:
            ppg_ok = ppa_ok = False
            rank = 0
        else:
            ppg_ok = row["ppg"] == truth["ppg"]
            ppa_ok = row["ppa"] == truth["ppa"]
            rank = row["fsa_top3"].index(truth["fsa"]) + 1 if truth["fsa"] in row["fsa_top3"] else 0
        arch = ppg_ok and ppa_ok and rank == 1
        tmpl = ppg_ok and ppa_ok and rank > 0
        acc["ppg_top1_accuracy"].append(float(ppg_ok))
        acc["ppa_top1_accuracy"].append(float(ppa_ok))
        acc["fsa_top1_accuracy"].append(float(rank == 1))
        acc["fsa_top2_accuracy"].append(float(rank in (1, 2)))
        acc["fsa_top3_accuracy"].append(float(rank in (1, 2, 3)))
        acc["fsa_mean_reciprocal_rank"].append(1.0 / rank if rank else 0.0)
        acc["architecture_top1_accuracy"].append(float(arch))
        acc["template_verification_success"].append(float(tmpl))
        cls[(truth["ppg"], truth["ppa"], truth["fsa"])].append(float(arch))
        grp[(truth["width"], truth["optimize"])].append(float(tmpl))
    out = {k: mean(v) for k, v in acc.items()}
    out["architecture_class_macro_accuracy"] = mean(mean(v) for v in cls.values())
    out["worst_group_template_success"] = min(mean(v) for v in grp.values())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", default=str(ROOT / "results"))
    ap.add_argument("--output", default=str(ROOT / "scoring" / "scores_train.json"))
    args = ap.parse_args()
    answers = json.loads((HERE / "dev_answers.json").read_text())
    ignore = other_split_ids()
    root = Path(args.results_root)
    names = sorted(p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")) if root.is_dir() else []
    result = {"slice": "train", "experiments": {"architecture_inference_accuracy": {"results": {}}, "verification_proxy": {"results": {}}}}
    for name in names:
        try:
            got = parse(root / name / "predictions.jsonl", answers, ignore)
            m = score(got, answers)
            print(f"[dev] {name}: {len(got)}/{len(answers)} development cases predicted")
        except Exception as exc:
            print(f"[dev] {name}: FAILED ({exc}); worst value in every metric")
            m = {k: 0.0 for k in ARCH_METRICS + VERIF_METRICS}
        result["experiments"]["architecture_inference_accuracy"]["results"][name] = {k: m[k] for k in ARCH_METRICS}
        result["experiments"]["verification_proxy"]["results"][name] = {k: m[k] for k in VERIF_METRICS}
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_text(json.dumps(result, indent=2, sort_keys=True))
    os.replace(tmp, out)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
