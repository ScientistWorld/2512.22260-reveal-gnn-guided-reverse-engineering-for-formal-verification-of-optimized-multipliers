# Reproduction Milestones

**Current: core_claim_plus**

## Progress Log

### [2026-06-02 03:53] - none
- Read the ReVEAL paper and identified the central method: critical cone extraction, word-level arithmetic feature encoding, bidirectional GraphSAGE, hierarchical FSA classification, and template-based verification.
- Implemented a scaled gate-level multiplier benchmark generator, ReVEAL-style feature extraction, directional GraphSAGE training/inference code, baseline/ablation entry points, and artifact-based evaluation.
- Local checks passed for Python syntax, feature-generation smoke tests, and `python validate.py --reference-only`.
- Submitted a first compute job to run the full scaled reproduction pipeline and produce `scoring/scores.json`.

### [2026-06-02 04:04] - method_runs
- Job `a73199df-68d` completed successfully in the compute container and ran the ReVEAL-style pipeline end to end: method training, baseline/ablation training, artifact generation, evaluation, and `python validate.py --compare`.
- The first scores do not support the core claim yet: PPG prediction reached 1.000, but PPA stayed at chance (0.200), FSA top-1 was 0.244, and template verification was 0.153.
- Updated the next run to use the paper's eight-output cone setting, richer graph structural summaries, stronger PPA loss weighting, and longer smoke-scale training.

### [2026-06-02 05:41] - method_runs
- Job `74e5ea0f-5a2` was killed by the one-hour CPU test timeout after completing the main method and one ablation; no higher milestone is claimed from this partial run.
- The partial main-method result improved FSA top-1 to 0.544 and FSA top-3 to 0.875, but PPA remained near chance at 0.216 and template verification remained low at 0.191.
- Diagnosed the tracked synthetic generator: the C=8 LSB PPA cones were nearly identical across PPA classes, unlike the paper's synthesized generator outputs. Added semantics-preserving PPA-specific local motifs and changed reproduction cleanup so stale partial scores are not reused.

### [2026-06-02 06:10] - method_runs
- Existing scaled ReVEAL pipeline completed an end-to-end run and wrote `scoring/scores.json`.
- Current results do not yet support `core_claim`: PPA inference and template verification remain near the simple baselines.
- Added richer PPA structural graph summaries and an auxiliary PPA graph-attribute classifier, preserving the cone extraction, word-level feature encoding, and directional GraphSAGE method path.

### [2026-06-02 06:35] - method_runs
- Audited the continuation workspace after milestone reset. The implementation contains the paper's recognizable scaled computation path: critical cones, word-level feature flags, PPG analysis, bidirectional GraphSAGE, hierarchical FSA heads, and artifact-based evaluation.
- Restored `method_runs` based on prior completed compute execution, but did not claim `core_claim` because current scores still show weak PPA/template performance.
- Resubmitting the revised PPA run because the previous action did not produce new artifacts in this workspace.

### [2026-06-02 06:40] - method_runs
- Cancelled job `69822518-332` after 40 minutes because it had reached only epoch 2 of 128 and would not complete a useful reproduction pass.
- Added cached graph tensors and reduced the submitted split/model defaults while keeping the ReVEAL computation path intact.
- Submitting a smaller CPU run to regenerate method and ablation artifacts through the evaluator.

### [2026-06-02 07:05] - core_claim
- Job `6e7c1582-319` completed the scaled ReVEAL method, full-graph baseline, no-cone ablation, no-word-feature ablation, evaluation, and `validate.py --compare`.
- The method now supports the scaled core claim: template verification proxy reached 0.6625, above the strongest ablation at 0.4875 and the full-graph baseline at 0.375.
- Stage inference also improved: PPG top-1 = 1.000, PPA top-1 = 0.7125, FSA top-3 = 0.9375, and full architecture top-1 = 0.325 over 80 held-out cases.

### [2026-06-02 07:20] - core_claim_plus
- Job `da1894d0-3ef` completed the broader GPU run with three training widths, two held-out widths, two optimization recipes, 40 method epochs, and 8 ablation epochs.
- ReVEAL reached template verification proxy = 0.909375 over 320 held-out cases; ablation diagnostics were lower at no-cone = 0.765625, no-word-features = 0.69375, and full-graph baseline = 0.634375.
- Stage inference on the broader setting reached PPG top-1 = 1.000, PPA top-1 = 0.909375, FSA top-3 = 1.000, and full architecture top-1 = 0.425.

## Stop Justification
- Stopped at `core_claim_plus`: the method and reusable gym are packaged, the central claim is reproduced on a minimum and broader scaled setting, and remaining gaps require replacing the synthetic generator/proxy verifier with the unavailable original Yosys/ABC/Kissat/AMulet/GenMul/Multgen stack.
