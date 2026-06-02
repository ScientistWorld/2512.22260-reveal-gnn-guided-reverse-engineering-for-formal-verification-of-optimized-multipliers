# Reproduction Milestones

**Current: none**

<!-- Milestone levels (update "Current" above as you progress):
  none             — just started, no meaningful progress yet
  method_runs      — the paper's method executes end-to-end without errors
  core_claim       — minimum experiment supports the paper's central claim
  core_claim_plus  — core claim reproduced on additional settings
  secondary_claims — secondary results or contributions reproduced
  majority         — more than half of reported results reproduced
  near_complete    — most results reproduced, only minor gaps remain
  full             — all reported results reproduced
-->

## Progress Log

### [2026-06-02 03:53] - none
- Read the ReVEAL paper and identified the central method: critical cone extraction, word-level arithmetic feature encoding, bidirectional GraphSAGE, hierarchical FSA classification, and template-based verification.
- Implemented a scaled gate-level multiplier benchmark generator, ReVEAL-style feature extraction, directional GraphSAGE training/inference code, baseline/ablation entry points, and artifact-based evaluation.
- Local checks passed for Python syntax, feature-generation smoke tests, and `python validate.py --reference-only`.
- Submitting a first compute job to run the full scaled reproduction pipeline and produce `scoring/scores.json`.

## Stop Justification
- Not stopped.
