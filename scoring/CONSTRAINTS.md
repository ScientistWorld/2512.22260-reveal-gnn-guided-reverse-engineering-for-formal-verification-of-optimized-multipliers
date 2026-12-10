# Scientist Constraints

## Problem Formulation
The input is an optimized multiplier netlist from `data/benchmark/` (with its
bit-width and optimization operator). The output is one prediction row per
case: PPG, PPA and a ranked list of at most three FSA candidates (see
`briefing/evaluation.md`). Methods may use any representation of the netlist
and any learning or non-learning approach.

## Data
- **Labeled data:** the labels in `data/benchmark/train.jsonl.xz` and the public
  development answers in `eval/train/dev_answers.json`, nothing else.
  - If you train on the development answers, say so. Your
    `scores_train.json` is then no longer a held-out estimate.
- **No additional labeled multipliers:**
  - Do not add labeled multipliers from your own generator, from public RTL
    generators, or from any other source.
  - The benchmark is about inference methods, not about data generation.
- **Unlabeled processing is allowed:** ABC (`data/downloads/bin/abc`) or other
  tools may be used to process the given netlists, for example to re-synthesize
  them or extract structure.
- **Hidden test:**
  - Do not read, reconstruct or guess the hidden-test labels.
  - Do not read anything under `eval/test/`.
  - Do not select models on the hidden test.

## Resource Accounting
- Submit predictions for every development and test case.
  - A missing case counts as wrong.
  - Duplicates or invalid labels void the whole run.
- Do not hide or drop hard cases, widths or operators.
- Training cost and inference time are not scored. Report them if a claim
  depends on them.

## Compliance Checklist
- [ ] Trained only on `train.jsonl.xz` labels (plus, if declared, the public development answers)
- [ ] No hidden-test labels, `eval/test/` files or hidden-test model selection used
- [ ] One valid row per development and test case in `results/<method>/predictions.jsonl`
- [ ] FSA candidates ranked, distinct, at most three
- [ ] Scores produced only by `scripts/evaluate.sh` / `evaluate_train.sh` / `evaluate_test.sh`
