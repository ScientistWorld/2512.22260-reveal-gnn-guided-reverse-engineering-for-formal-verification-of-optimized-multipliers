# Evaluation Targets

All targets are measured by `eval/test/evaluate.py` on the hidden test (810
cases) and, with the same definitions, by `eval/train/evaluate.py` on the
public development slice (360 cases). Run `bash scripts/evaluate.sh`.

## Primary: architecture_inference_accuracy
Recover the (PPG, PPA, FSA) architecture of optimized multipliers at unseen bit-widths.
- **Benefit metrics:**
  - `architecture_top1_accuracy` (primary);
  - `fsa_mean_reciprocal_rank`.
- **Constraint metric:** `largest_width_architecture_accuracy` (scalability: accuracy at 128 bits).
- **Reference (`reveal`, seed 0):** 0.796 / 0.864 / 0.678.
- **Paper:** 0.85 exact architecture accuracy (Table 3).
- **Comparison runs:**
  - `reveal_no_cone_extraction`, the paper's Table 8 ablation;
  - `reveal_no_word_features`, the paper's Table 8 ablation;
  - `full_graph_baseline`, a GNN on the whole netlist with basic node features;
  - `structural_knn`, nearest training netlist on global statistics.

## Constraint: verification_proxy
The candidate templates passed to equivalence checking must contain the correct one.
- **Benefit metric:** `template_verification_success` (primary).
- **Constraint metric:** `worst_group_template_success`, the minimum over (width, operator) groups.
- **Reference:** 0.944 / 0.889.
- **Paper:** 255 of 256 circuits verified with the top-3 templates (Table 5).

## Paper claims reproduced (hidden test; seed spread in `HARDENING.md`)
- **The paper's method beats a full-graph GNN baseline:**
  - Arch@1 0.796 vs 0.511–0.554 over 3 seeds;
  - at 128 bits, 0.678 vs 0.189–0.211.
- **Word-level features help:** without them, Arch@1 is 0.616–0.699 over 3 seeds.
- **Cone extraction is needed at scale:**
  - without it, accuracy at 128 bits collapses to 0.156–0.278 over 3 seeds, against 0.678 with it;
  - template success at 128 bits falls to 0.41–0.58, against 0.93;
  - overall Arch@1 is 0.709–0.741.
