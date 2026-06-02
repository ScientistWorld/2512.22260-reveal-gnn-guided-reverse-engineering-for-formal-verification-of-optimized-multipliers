# Reproduction Milestones

**Current: method_runs**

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

### [2026-06-02 04:04] - method_runs
- Job `a73199df-68d` completed successfully in the compute container and ran the ReVEAL-style pipeline end to end: method training, baseline/ablation training, artifact generation, evaluation, and `python validate.py --compare`.
- The first scores do not support the core claim yet: PPG prediction reached 1.000, but PPA stayed at chance (0.200), FSA top-1 was 0.244, and template verification was 0.153.
- Updated the next run to use the paper's eight-output cone setting, richer graph structural summaries, stronger PPA loss weighting, and longer smoke-scale training.

## Stop Justification
- Not stopped.
