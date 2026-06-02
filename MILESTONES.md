# Reproduction Milestones

**Current: method_runs**

## Progress Log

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

## Stop Justification
- Not stopped. A fresh method job is being submitted; do not treat the current state as final.
