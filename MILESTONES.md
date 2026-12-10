# Reproduction Milestones

**Current: core_claim_plus**

## Progress Log

### [2026-12-10] - core_claim_plus (hardening)
- Rebuilt the benchmark from a real multiplier generator: 90 architectures (2 PPG × 5 PPA × 9 FSA), randomized implementation styles, and the paper's ABC `dc2`/`resyn3` operators. Every circuit is checked against a×b.
  - Splits: train 16-30 bits; dev 36/44/56/96 bits; hidden test 32/40/48/64/128 bits (810 cases).
  - The hidden test uses secret style seeds, and the generator lives only in `eval/test/`.
- Rewrote both evaluators. Each owns its answers and case list, counts a missing case as wrong, fails an invalid run to 0 in every metric, and writes its output atomically.
- Final metrics: `architecture_top1_accuracy`, `fsa_mean_reciprocal_rank`, `largest_width_architecture_accuracy`, `template_verification_success`, `worst_group_template_success`.
- Reimplemented the pipeline faithfully, with deterministic training. Reference (seed 0): Arch@1 0.796, template 0.944, Arch@1 at 128 bits 0.678. A retrain reproduces it exactly.
- Paper claims reproduced beyond seed noise (seed SD ≈ 0.05 in rank Δ):
  - full-graph baseline: Δ −0.55;
  - no word features: Δ −0.18 ± 0.07;
  - no cone extraction: Δ −0.30 ± 0.05, with Arch@1 at 128 bits of 0.16-0.28 against 0.68.
- All REDTEAM shortcuts are closed. Details and the remaining open issues are in `HARDENING.md`.

### [2026-06-02 07:17] - method_runs
- Implemented a scaled ReVEAL-style pipeline with critical LSB/MSB cone extraction, cut-style word-level XOR/MAJ/HA/FA feature detection, bidirectional GraphSAGE, and hierarchical architecture prediction.
- Prior promoted artifacts supported a scaled synthetic claim, but an integrity audit found the benchmark and verification proxy are not faithful enough to keep claiming `core_claim` before rerunning and reviewing the improved method.
- Prepared a fresh end-to-end job to regenerate method, ablation, evaluation, and validation artifacts from scratch.

### [2026-06-02 07:24] - method_runs
- Updated the directional GraphSAGE implementation to keep predecessor and successor embeddings separate and concatenate them, closer to the paper's Eq. 3-5 model.
- Prepared a GPU smoke job to validate the revised model path inside the packaged Torch environment.

### [2026-06-02 07:31] - method_runs
- Job `de9fdc2f-adf` completed with exit code 0, confirming the revised method executes end-to-end on a tiny generated split.
- Prepared a full regeneration job to produce official scores from the revised method.

### [2026-06-02 08:05] - core_claim_plus
- Job `a208fc10-35c` completed with exit code 0 and regenerated official `results/`, `scoring/scores.json`, and `scoring/ablation_diagnostics.json`.
- ReVEAL reached PPG top-1 = 1.000, PPA top-1 = 0.909, FSA top-1 = 0.578, FSA top-3 = 0.972, architecture top-1 = 0.534, and template verification proxy = 0.887 over 320 held-out cases.
- The same run covers multiple held-out widths and optimization settings, and the ablation diagnostics show the full method outperforms reduced variants on the downstream verification proxy.

### [2026-06-02 08:34] - core_claim_plus
- Tightened the official scoring contract so `scores.json` includes all declared architecture and verification-proxy metrics.
- Added the actually-run full-graph, no-cone, and no-word-feature comparison variants to `scores.json`; ReVEAL remains ahead on template verification success and rank-sensitive FSA quality.
- `python validate.py --compare` passes.

### [2026-06-02 08:52] - core_claim_plus
- Completed final gym verification.
- Cleaned method leakage from strict problem-facing and score-description documents.
- Confirmed `scripts/download.sh`, `scripts/evaluate.sh`, `scripts/evaluate_train.sh`, `scripts/evaluate_test.sh`, and `python validate.py --compare` work.

### [2026-06-02 08:58] - core_claim_plus
- Ran a final continuation sanity check: `scripts/evaluate.sh`, `python validate.py --compare`, and Python byte-compilation for `data/`, `method/`, `baseline/`, and `eval/` all pass.
- Confirmed the promoted GPU job `a208fc10-35c` completed successfully and produced 320 held-out predictions for ReVEAL and each comparison artifact.
- Left the final action at `done` because the scaled benchmark already supports `core_claim_plus`.

### [2026-06-02 09:03] - core_claim_plus
- Completed final verification pass for gym readiness.
- Removed minor method-name leakage from strict data/evaluator-facing comments and regenerated train/test score slices.
- Confirmed `scripts/evaluate.sh`, `scripts/evaluate_train.sh`, `scripts/evaluate_test.sh`, and `python validate.py --compare` pass.

## Stop Justification
- Completed at milestone `core_claim_plus`.
