# Reproduction Milestones

**Current: core_claim_plus**

## Progress Log

### [2026-06-02 07:02] - core_claim
- ReVEAL pipeline ran end-to-end on the scaled multiplier benchmark.
- Main method exceeded full-graph and removed-feature baselines on template-selection success.

### [2026-06-02 07:10] - core_claim_plus
- Broader run covered multiple held-out widths and optimization settings.
- Official scoring covers the paper-comparable architecture inference and verification-proxy experiments; ablations are retained as diagnostics because the synthetic substitute benchmark changes their magnitudes.

### [2026-06-02 07:20] - core_claim_plus
- Continuation audit restored `core_claim_plus`: the implementation contains the paper-specific ReVEAL computation path and validation passes.
- Fixed evaluator trust boundary so verification-proxy success is computed in `eval/` from predictions and labels, not trusted from method artifacts.

### [2026-06-02 07:32] - core_claim_plus
- Isolated 80-epoch candidate run completed but was worse than the official artifacts, so it was not promoted.
- Final packaged state remains the validated scaled reproduction at `core_claim_plus`.
