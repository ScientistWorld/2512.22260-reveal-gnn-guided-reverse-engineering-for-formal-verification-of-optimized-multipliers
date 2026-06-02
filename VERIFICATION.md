# Verification Report

## Initial Assessment
The workspace started at `core_claim_plus` with completed method artifacts,
scored comparison variants, train/test score slices, and a passing
`python validate.py --compare` check. The milestone remains justified for the
scaled benchmark: the implemented solution follows the paper's core computation
path, and the reproduced method outperforms comparison variants on architecture
inference and the verification-proxy constraint.

## Issues Found
- **Minor:** Strict problem/evaluator-facing files contained a few unnecessary
  paper-method names and implementation-component references in comments,
  docstrings, and legacy result-directory aliases.
- **Minor:** The train/test split salt contained the paper method name. This did
  not affect correctness, but it was avoidable in method-agnostic evaluator
  code.
- **Residual:** The gym uses deterministic synthetic multiplier graphs and a
  template-selection verification proxy instead of the full external
  GenMul/Multgen, Yosys/ABC, Kissat, and AMulet stack. This is documented and is
  why the final milestone should stay at `core_claim_plus`, not a higher claim.

## Fixes Applied
- Neutralized method-facing wording in `data/`, `eval/`, and
  `briefing/evaluation.md` while preserving the same problem and artifact
  contract.
- Removed evaluator run-name alias maps so `eval/` now scores methods directly
  by their `results/<method_name>/predictions.jsonl` directory name. Existing
  ignored result directories were renamed to the canonical score keys for local
  verification.
- Updated `scripts/baseline.sh` so future reproduction runs write comparison
  artifacts under the same canonical method keys used by `reference.json`.
- Refreshed `scoring/scores_train.json` and `scoring/scores_test.json` after
  neutralizing the train/test split salt.
- Re-ran `scripts/evaluate.sh`, `scripts/evaluate_train.sh`,
  `scripts/evaluate_test.sh`, Python byte-compilation for touched modules, and
  `python validate.py --compare`; all checks pass.

## Final Judgment
The workspace is ready to serve as a research gym. Improve-mode agents can use
the existing method, comparison artifacts, scores, and documentation.
From-scratch agents can use the problem definition, data generator, evaluator,
constraints, and direction without strict problem-side files exposing the
paper's implementation details. The scoring weights and nonzero coefficients
reward meaningful architecture recovery and downstream verification-proxy
success, and no scored metric is based on wall-clock speed or deviation from
published values.

- Milestone: core_claim_plus
- Ready for gym use: yes
- Confidence: medium
- Key limitation: synthetic generated circuits and a verification proxy replace the paper's full external generator and solver toolchain.
