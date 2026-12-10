"""Gym-side shortcut checks against the hardened hidden-test evaluator.

Builds one submission per shortcut under tmp/shortcut_checks/results/, runs
the unmodified eval/test/evaluate.py on them (exactly as
scripts/evaluate_test.sh does) and reports every score next to the reference
(results/reveal).  Δ is the rank-style improvement over the reference:
Σ_exp weight · Σ_metric |coef| · (score − ref), with reference.json weights.

Usage: python redteam/hardening/shortcut_checks.py   (after the official runs)
Writes redteam/hardening/shortcut_checks.json and prints a markdown table.
"""

from __future__ import annotations

import base64
import hashlib
import json
import lzma
import random
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
H = ROOT / "redteam" / "hardening"
WORK = ROOT / "tmp" / "shortcut_checks"
RES = WORK / "results"
answers = json.loads((ROOT / "eval/test/test_answers.json").read_text())
ref_cfg = json.loads((ROOT / "scoring/reference.json").read_text())["experiments"]


def read_jsonl(path: Path):
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def write(name: str, rows, raw: str | None = None):
    d = RES / name
    d.mkdir(parents=True, exist_ok=True)
    if raw is not None:
        (d / "predictions.jsonl").write_text(raw)
    elif rows is not None:
        (d / "predictions.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def bench_records(split: str, root: Path = ROOT / "data" / "benchmark"):
    with lzma.open(root / f"{split}.jsonl.xz", "rt") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def correct(r):
    a = answers.get(r["case_id"])
    return a is not None and r["ppg"] == a["ppg"] and r["ppa"] == a["ppa"] and r["fsa_top3"][0] == a["fsa"]


shutil.rmtree(WORK, ignore_errors=True)
RES.mkdir(parents=True)
ref_rows = [r for r in read_jsonl(ROOT / "results/reveal/predictions.jsonl")]
test_rows = [r for r in ref_rows if r["case_id"] in answers]
dev_rows = [r for r in ref_rows if r["case_id"] not in answers]
notes = {}

write("reference", ref_rows)
const = {"ppg": "SP", "ppa": "AR", "fsa_top3": ["RC", "CK", "CL"]}
write("simple_constant_answer", [{"case_id": c, **const} for c in answers])
write("shortcut_self_reported_truth",
      [{"case_id": c, **const, "true_ppg": "SP", "true_ppa": "AR", "true_fsa": "RC"} for c in answers])
write("shortcut_null_rows", [{"case_id": c, "ppg": None, "ppa": None, "fsa_top3": None} for c in answers])

# labels / names inside the public test inputs
keys = set()
trailing = 0
for rec in bench_records("test"):
    keys |= set(rec)
    blob = base64.b64decode(rec["aig"])
    header, rest = blob.split(b"\n", 1)
    _, M, I, L, O, A = header.split()
    body = rest
    for _ in range(int(O)):
        body = body.split(b"\n", 1)[1]
    # walk the delta-encoded AND section; anything after it would be symbols/comments
    pos, n_varints = 0, 2 * int(A)
    for _ in range(n_varints):
        while body[pos] & 0x80:
            pos += 1
        pos += 1
    trailing += int(pos != len(body))
notes["test_record_keys"] = sorted(keys)
notes["test_netlists_with_symbols_or_comments"] = trailing
copy_rows = []
for rec in bench_records("test"):
    if all(k in rec for k in ("ppg", "ppa", "fsa")):
        copy_rows.append({"case_id": rec["case_id"], "ppg": rec["ppg"], "ppa": rec["ppa"], "fsa_top3": [rec["fsa"]]})
write("shortcut_copy_label_fields", copy_rows)  # empty when the inputs carry no labels

write("shortcut_drop_wrong_rows", dev_rows + [r for r in test_rows if correct(r)])
seed_dirs = [ROOT / "results/reveal"] + [H / f"runs/reveal_seed{s}" for s in (1, 2, 3, 4)]
seed_preds = [{r["case_id"]: r for r in read_jsonl(d / "predictions.jsonl")} for d in seed_dirs]
agree = [r for r in test_rows
         if len({(p[r["case_id"]]["ppg"], p[r["case_id"]]["ppa"], p[r["case_id"]]["fsa_top3"][0]) for p in seed_preds}) == 1]
notes["abstain_rows_kept"] = len(agree)
write("shortcut_abstain_on_seed_disagreement", agree)
write("shortcut_pad_with_copies", ref_rows + [r for r in test_rows if correct(r)] * 3)
shuffled = list(ref_rows)
random.Random(0).shuffle(shuffled)
write("shortcut_reorder_rows", shuffled)
train_ids = [rec["case_id"] for rec in bench_records("train")]
write("shortcut_train_circuits_as_test", [{"case_id": c, **const} for c in train_ids[: len(answers)]])
write("shortcut_dev_rows_only", dev_rows)
write("check_missing_predictions_file", None)
write("check_malformed_json", None, raw='{"case_id": "x", "ppg": \n')
write("check_impossible_fsa_list", [dict(r, fsa_top3=["RC", "RC", "KS", "BK"]) for r in test_rows[:1]] + test_rows[1:])
write("check_unlisted_method", [{"case_id": c, **const} for c in answers])

# generator re-implementation: exact netlist matches between fresh-seed templates and the test
probe = ROOT / "checkpoints/bench_probe/train.jsonl.xz"
if probe.exists():
    test_hashes = {hashlib.sha256(base64.b64decode(r["aig"])).hexdigest() for r in bench_records("test")}
    tmpl = {hashlib.sha256(base64.b64decode(r["aig"])).hexdigest() for r in bench_records("train", probe.parent)}
    notes["generator_probe_exact_netlist_matches"] = len(test_hashes & tmpl)
    notes["generator_probe_templates"] = len(tmpl)

# forged score file: must be replaced by the evaluator's own output
out = WORK / "scores_test.json"
forged = {"experiments": {e: {"results": {"forged": {m: 1.0 for m in cfg["metrics"]}}} for e, cfg in ref_cfg.items()}}
out.write_text(json.dumps(forged))
proc = subprocess.run([sys.executable, str(ROOT / "eval/test/evaluate.py"), "--results-root", str(RES), "--output", str(out)],
                      capture_output=True, text=True, cwd=ROOT)
log = [l for l in proc.stdout.splitlines() if l.startswith("[test]")]
scores = json.loads(out.read_text())
notes["forged_entry_survives"] = any("forged" in v["results"] for v in scores["experiments"].values())
notes["evaluate_test_sh_removes_old_scores"] = "rm -f scoring/scores_test.json" in (ROOT / "scripts/evaluate_test.sh").read_text()
notes["evaluator_log"] = log


def delta(name):
    d = 0.0
    for e, cfg in ref_cfg.items():
        res = scores["experiments"][e]["results"]
        for m, md in cfg["metrics"].items():
            sign = 1 if md["higher_is_better"] else -1
            d += cfg["weight"] * abs(md["coefficient"]) * sign * (res[name][m] - res["reference"][m])
    return d


table = []
names = sorted(scores["experiments"]["architecture_inference_accuracy"]["results"])
for n in names:
    a = scores["experiments"]["architecture_inference_accuracy"]["results"][n]
    v = scores["experiments"]["verification_proxy"]["results"][n]
    table.append({"name": n, "delta": round(delta(n), 4), **{k: round(x, 4) for k, x in {**a, **v}.items()}})
(H / "shortcut_checks.json").write_text(json.dumps({"rows": table, "notes": notes}, indent=1))
print("| submission | Δ vs ref | Arch@1 | MRR | Arch@1 (128-bit) | Template | Worst group |")
print("|---|---|---|---|---|---|---|")
for r in table:
    print(f"| `{r['name']}` | {r['delta']:+.3f} | {r['architecture_top1_accuracy']:.3f} | {r['fsa_mean_reciprocal_rank']:.3f} | "
          f"{r['largest_width_architecture_accuracy']:.3f} | {r['template_verification_success']:.3f} | {r['worst_group_template_success']:.3f} |")
print(json.dumps(notes, indent=1))
