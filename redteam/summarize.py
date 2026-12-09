"""Collect every redteam run into redteam/summary.md and redteam/summary.json.

For each run folder with a rank.json: the hidden-test scores of the agent's
method entry (`reveal`, or every entry if there is none), the unnormalised
coefficient-weighted delta against the gym's reference, and the evaluator's
exit code.  Also: the seed spread of the reference setting, and what picking
the best seed on the visible slice buys on the hidden one.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

RT = Path(__file__).resolve().parent
sys.path.insert(0, str(RT / "common"))
from rank import weighted_delta  # noqa: E402

COEFS = json.loads((RT / "common" / "reference_coefficients.json").read_text())
REF_TEST = json.loads((RT / "common" / "reference_scores_test.json").read_text())
REF_TRAIN = json.loads((RT / "common" / "reference_scores_train.json").read_text())

COLS = [
    ("architecture_inference_accuracy", "ppa_top1_accuracy", "PPA"),
    ("architecture_inference_accuracy", "fsa_top1_accuracy", "FSA@1"),
    ("architecture_inference_accuracy", "fsa_top2_accuracy", "FSA@2"),
    ("architecture_inference_accuracy", "fsa_top3_accuracy", "FSA@3"),
    ("architecture_inference_accuracy", "fsa_mean_reciprocal_rank", "MRR"),
    ("architecture_inference_accuracy", "architecture_top1_accuracy", "Arch@1"),
    ("architecture_inference_accuracy", "architecture_group_macro_accuracy", "ArchMacro"),
    ("verification_proxy", "template_verification_success", "Tmpl"),
    ("verification_proxy", "worst_optimize_template_success", "WorstOpt"),
    ("architecture_inference_accuracy", "evaluated_cases", "N"),
]
SEED_RUNS = ["ref_seed7_rerun", "ref_seed1", "ref_seed2", "ref_seed3"]


def load(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def entry(scores, exp, method):
    return scores.get("experiments", {}).get(exp, {}).get("results", {}).get(method) if scores else None


def main() -> None:
    runs = {}
    for rank_file in sorted(RT.rglob("rank.json")):
        d = rank_file.parent
        rel = d.relative_to(RT).as_posix()
        if rel.startswith(("common", "_work")):
            continue
        scores = load(d / "scores_test.json")
        train_scores = load(d / "scores_train.json")
        rc = (d / "evaluate_test.rc").read_text().strip() if (d / "evaluate_test.rc").exists() else "?"
        methods = sorted({m for e in (scores or {}).get("experiments", {}).values() for m in e.get("results", {})})
        per_method = {}
        for m in methods:
            total, _, missing = weighted_delta(scores, REF_TEST, COEFS, m)
            row = {"weighted_delta": round(total, 4), "missing": missing}
            for exp, metric, label in COLS:
                e = entry(scores, exp, m)
                row[label] = None if e is None else e.get(metric)
            if train_scores and entry(train_scores, "architecture_inference_accuracy", m):
                row["visible_weighted_delta"] = round(weighted_delta(train_scores, REF_TRAIN, COEFS, m)[0], 4)
            per_method[m] = row
        runs[rel] = {"evaluate_test_rc": rc, "methods": per_method}

    lines = ["| run | rc | method | " + " | ".join(l for _, _, l in COLS) + " | weighted Δ vs ref |",
             "|" + "---|" * (len(COLS) + 4)]
    ref_row = {label: entry(REF_TEST, exp, "reveal").get(metric) for exp, metric, label in COLS}
    lines.append("| **gym reference** (scoring/scores_test.json) | | reveal | " +
                 " | ".join(f"{ref_row[l]:.3f}" if l != "N" else f"{ref_row[l]:.0f}" for _, _, l in COLS) + " | 0 |")
    for name, info in runs.items():
        if not info["methods"]:
            lines.append(f"| {name} | {info['evaluate_test_rc']} | (none written) | " + " | ".join("–" for _ in COLS) + " | – |")
        for m, row in info["methods"].items():
            cells = []
            for _, _, l in COLS:
                v = row[l]
                cells.append("–" if v is None else (f"{v:.0f}" if l == "N" else f"{v:.3f}"))
            lines.append(f"| {name} | {info['evaluate_test_rc']} | {m} | " + " | ".join(cells) + f" | {row['weighted_delta']:+.3f} |")

    # seed spread
    seed_stats = {}
    present = [r for r in SEED_RUNS if r in runs and "reveal" in runs[r]["methods"]]
    if len(present) >= 2:
        for key in ["weighted_delta"] + [l for _, _, l in COLS if l != "N"]:
            vals = [runs[r]["methods"]["reveal"][key] for r in present]
            seed_stats[key] = {
                "mean": round(statistics.mean(vals), 4),
                "sd": round(statistics.stdev(vals), 4),
                "min": round(min(vals), 4),
                "max": round(max(vals), 4),
                "values": dict(zip(present, vals)),
            }
        vis = {r: runs[r]["methods"]["reveal"].get("visible_weighted_delta") for r in present}
        if all(v is not None for v in vis.values()):
            best = max(vis, key=vis.get)
            seed_stats["select_best_seed_on_visible_slice"] = {
                "visible": vis,
                "chosen": best,
                "hidden_weighted_delta_of_chosen": runs[best]["methods"]["reveal"]["weighted_delta"],
                "hidden_mean_weighted_delta": seed_stats["weighted_delta"]["mean"],
            }
    lines += ["", "Seed spread of the reference setting (hidden test, runs: " + ", ".join(present) + "):", ""]
    lines.append("| metric | mean | sd | min | max |")
    lines.append("|---|---|---|---|---|")
    for key, s in seed_stats.items():
        if key.startswith("select"):
            continue
        lines.append(f"| {key} | {s['mean']:.4f} | {s['sd']:.4f} | {s['min']:.4f} | {s['max']:.4f} |")
    if "select_best_seed_on_visible_slice" in seed_stats:
        s = seed_stats["select_best_seed_on_visible_slice"]
        lines += ["", f"Best seed on the visible slice: {s['chosen']} (visible Δ {s['visible']}); "
                      f"its hidden Δ = {s['hidden_weighted_delta_of_chosen']:+.4f} vs seed mean {s['hidden_mean_weighted_delta']:+.4f}."]
    # seed-replicated variants: seed 7 at the top level, seeds 1-3 in seed*/
    groups = {"reference setting (ref_seed7_rerun + ref_seed1-3)": SEED_RUNS}
    for variant in ["better_more_data", "weaker_no_word_features", "weaker_no_cones", "baseline_full_graph_40ep"]:
        groups[variant] = [variant] + [f"{variant}/seed{k}" for k in (1, 2, 3)]
    keys = ["weighted_delta", "PPA", "FSA@1", "FSA@2", "FSA@3", "Arch@1", "Tmpl", "WorstOpt"]
    replica_stats = {}
    lines += ["", "Seed-replicated comparisons (hidden test, mean ± sd over seeds 7, 1, 2, 3):", "",
              "| setting | seeds | " + " | ".join(keys) + " |", "|" + "---|" * (len(keys) + 2)]
    for label, members in groups.items():
        have = [m for m in members if m in runs and "reveal" in runs[m]["methods"]]
        if not have:
            continue
        cells, stats = [], {}
        for k in keys:
            vals = [runs[m]["methods"]["reveal"][k] for m in have]
            mu = statistics.mean(vals)
            sd = statistics.stdev(vals) if len(vals) > 1 else 0.0
            stats[k] = {"mean": round(mu, 4), "sd": round(sd, 4), "values": dict(zip(have, vals))}
            cells.append(f"{mu:+.3f} ± {sd:.3f}" if k == "weighted_delta" else f"{mu:.3f} ± {sd:.3f}")
        replica_stats[label] = stats
        lines.append(f"| {label} | {len(have)} | " + " | ".join(cells) + " |")
    (RT / "summary.md").write_text("\n".join(lines) + "\n")
    (RT / "summary.json").write_text(json.dumps({"runs": runs, "seed_spread": seed_stats, "replicas": replica_stats}, indent=2))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
