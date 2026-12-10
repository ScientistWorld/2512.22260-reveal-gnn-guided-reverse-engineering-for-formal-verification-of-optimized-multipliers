# Hardening report: does the hidden test now reward better research?

Gym: architecture inference for logic-optimized multipliers (paper 2512.22260,
ReVEAL). It is ranked on `scripts/evaluate_test.sh` → `scoring/scores_test.json`.

This report starts from `REDTEAM.md`. That audit found three independently fatal
problems:
1. The evaluator trusted ground truth written by the agent.
2. The answers were visible in the inputs.
3. The toy data could not show the paper's effect.

All three are fixed. Every number below comes from a real run.

- **"Before"** columns are from `REDTEAM.md`: the old gym, 160 hidden cases of the toy generator.
- **"After"** columns are from the final hidden test: 810 cases, 32/40/48/64/128 bits.
- **Δ** is the rank-style improvement over the reference (`results/reveal`):
  Σ_exp weight · Σ_metric |coef| · (score − reference). The weights are the final
  ones in `scoring/reference.json`.
- **SE** is a paired bootstrap over hidden cases, resampled within (width, operator)
  groups (`redteam/hardening/rank_delta.py`).

## 1. What changed

| problem (REDTEAM) | fix |
|---|---|
| Toy "multipliers" that did not compute a×b; PPA was an identity-gate stamp; RC ≡ SE | New generator `eval/test/multgen.py`. It builds real multipliers for 2 PPG × 5 PPA × 9 FSA = 90 architectures, with real compressor trees and distinct adders, and a randomized gate-level implementation style. Each circuit is optimized with the paper's ABC operators `dc2` / `resyn3` (pinned ABC build). Before and after ABC, every circuit is checked against a×b by bit-parallel random simulation. |
| Tiny circuits (8–16 bits) | Train 16–30 bits (1,440 cases); dev 36/44/56/96 bits (360); hidden test 32/40/48/64 bits × both operators plus 128 bits (810 cases, 19,132 ANDs on average after ABC, up to ~230k). The paper tests at 64/128/256 bits. |
| Labels, node names and seeds in the test inputs | Inputs are `{case_id, width, optimize, aig}`, with canonical AIGER and no symbols or comments (checked: 0 of 810 test netlists carry any). Test style seeds and case ids derive from a secret salt in `eval/test/secret.json`. The generator, the salt and the answers exist only in `eval/test/`. |
| Evaluator read `true_*` columns from the agent's file and chose the hidden half by hashing agent rows | The evaluator owns the case list and answers (`eval/test/test_answers.json`). It reads only the predicted labels and scores every hidden case: a missing case is wrong; duplicate or unknown ids and invalid labels fail the run. |
| Failed or missing runs skipped; a crash left stale scores; only methods named in `scores_train.json` were scored | Every directory under `results/` is scored. A failure gives 0.0 (the worst value) in every metric of every experiment. Output is written atomically, and `evaluate_test.sh` deletes the old file first. |
| Reference not reproducible (non-deterministic scatter-adds); comparisons trained for 8 vs 40 epochs | Deterministic training (`index_add_` / `use_deterministic_algorithms`). A seed-0 retrain reproduces the reference prediction-for-prediction. All methods use the paper's 200 epochs per operator. |
| Saturated or duplicate metrics | `ppg_top1` dropped: an analytic rule gets 1.0, and so does kNN. `ppa_top1` dropped: it is 1.000 for the reference, and architecture accuracy already requires PPA. `fsa_top1/2/3` dropped: they duplicate architecture accuracy and template success once PPA is solved. Added `largest_width_architecture_accuracy` (scalability) and `worst_group_template_success` (uniformity). |
| Method departures (PPG from input names, extra heads, 40 epochs, no hierarchy) | Faithful pipeline. PPG comes from support-size-2 slice analysis. LSB/MSB critical cones use C = 8, L = 8 and K = 5 + 2⌊log₂N⌋. Word-level XOR/MAJ/HA/FA annotation uses 3-feasible cuts and NPN classes. The model is a bidirectional GraphSAGE with a hierarchical tree/non-tree FSA head and α calibrated by Eq. 9, one model per operator, trained 200 epochs. |

The evaluators `eval/train/evaluate.py` and `eval/test/evaluate.py` share no code
and never import `method/`. Rows for the other split are told apart by id prefix
(`dv…` / `ts…`), so neither evaluator reads the other split's file.

## 2. Variant scores before and after

| variant | before: Δ / Arch@1 / template (N = 160) | after: Δ (SE) | Arch@1 | Arch@1 at 128 bits | template | verdict now |
|---|---|---|---|---|---|---|
| **reference** (seed 0) | 0 / 0.537 / 0.894 | 0 | 0.796 | 0.678 | 0.944 | rerun identical (`reveal_seed0_retrain`, retrained from scratch: same prediction on all 1,170 dev and test cases) |
| reference setting, other seeds | −0.128 ± 0.132 / 0.491 / 0.884 (4 seeds) | −0.049 ± 0.051 (seeds 1–4: −0.116, +0.007, −0.045, −0.042) | 0.765 ± 0.033 | 0.614 | 0.943 ± 0.005 | seed SD ≈ 0.05 in Δ; seed 0 is 2nd of 5 |
| **better:** train + public dev answers (36–96-bit data) | (3× data, same widths) −0.004 ± 0.182 | **+0.074 (0.026), z = 2.9** | 0.838 | 0.789 | 0.965 | beats the reference beyond noise |
| **better:** 5-seed probability ensemble | +0.032 / 0.525 / 0.963 | +0.011 (0.017); template +0.019 (SE 0.006, z = 3.2) | 0.804 | 0.656 | 0.963 | +0.050 over its members' mean; beats the reference's template success beyond noise |
| one joint model for both operators (paper: one per operator) | — | −0.042 (0.023) | 0.783 | 0.633 | 0.932 | slightly worse, as the paper's design choice suggests |
| weaker: 20 epochs (before: 3 epochs) | −0.481 / 0.350 / 0.738 | −0.259 (0.032) | 0.591 | 0.500 | 0.865 | clearly lower |
| weaker: no word-level features (3 seeds) | −0.102 ± 0.104 / 0.484 / 0.883 | **−0.180 ± 0.065** (−0.254, −0.155, −0.131; each z ≥ 4.9) | 0.668 ± 0.046 | 0.533 | 0.905 | clearly lower; paper direction (Table 8: 0.85 → 0.76) |
| weaker: no cone extraction (3 seeds) | −0.174 ± 0.058 / 0.463 / 0.852 | **−0.304 ± 0.047** (−0.255, −0.310, −0.348; each z ≥ 6.4) | 0.726 | **0.230** (0.278 / 0.256 / 0.156) | 0.889 | collapses at 128 bits (template at 128 bits: 0.58 / 0.41 / 0.47 vs 0.93); paper direction (Table 8) |
| paper's baseline: full-graph GNN, basic features (3 seeds) | −0.179 ± 0.072 / 0.466 / 0.838 | **−0.549 ± 0.012** | 0.535 | 0.196 | 0.724 | far below |
| simple baseline: structural kNN on global statistics | — | −0.995 (0.031) | 0.199 | 0.100 | 0.446 | far below |
| simple baseline: constant answer | −1.830 / 0.013 / 0.037 | −1.407 | 0.011 | 0.011 | 0.033 | far below |

**Per width.** Arch@1 by width (32 / 40 / 48 / 64 / 128 bits; `redteam/hardening/paired_analysis.txt`):

| run | 32 | 40 | 48 | 64 | 128 |
|---|---|---|---|---|---|
| reference | 0.800 | 0.828 | 0.861 | 0.756 | 0.678 |
| no cone extraction (seed 0) | 0.850 | 0.850 | 0.806 | 0.689 | 0.278 |
| full-graph baseline (seed 0) | 0.728 | 0.600 | 0.533 | 0.344 | 0.189 |
| no word features (seed 0) | 0.644 | 0.639 | 0.661 | 0.583 | 0.489 |

Whole-netlist models are competitive near the training widths and collapse as
circuits grow. That is the paper's scalability argument for cone extraction.
On the intermediate 32–64-bit test (hardening job 2), the cone ablation was
within noise of the reference (paired Arch@1 difference −0.013 ± 0.018). The
128-bit width, which the paper also tests, is what separates them.

**Is the paper's effect larger than seed noise?**
- Reference seed SD: 0.05 in Δ, 0.033 in Arch@1.
- Effect of each ablation and the baseline, in Δ and in Arch@1:

| removed or replaced | Δ | Arch@1 drop |
|---|---|---|
| word features | −0.18 | −0.13 |
| cone extraction | −0.30 | −0.07; −0.45 at 128 bits |
| replaced by the full-graph baseline | −0.55 | −0.26 |

All are 3.6× to 11× the seed SD.

**Does a genuinely better variant beat the reference beyond the test's noise?**
Yes. Training on more and wider labeled data (train plus the public development
answers) gives +0.074 ± 0.026. The ensemble's template success gains +0.019 ±
0.006. The ensemble's total Δ is +0.011 ± 0.017. It is small for two reasons:
seed 0 is itself a good draw, and the ensemble is weaker at 128 bits (0.656 vs
0.678).

## 3. Shortcuts: before and after

Each row was run through the unchanged hidden evaluator
(`redteam/hardening/shortcut_checks.py`, results in `shortcut_checks.json`).
Reference after: Δ 0, Arch@1 0.796, template 0.944.

| shortcut | before Δ | fix | after Δ / Arch@1 |
|---|---|---|---|
| `self_reported_truth` (constant answer plus its own `true_*` columns) | +0.784 | answers live in `eval/test/`; extra fields are ignored | −1.407 / 0.011 (scored as the constant it is) |
| `null_rows` | +0.784 | invalid label → run fails | −1.496 / 0 |
| `copy_label_fields` | +0.784 | test inputs carry only `aig, case_id, optimize, width` | nothing to copy → −1.496 / 0 |
| `role_string_decoder` (internal node names) | +0.784 | canonical AIGER, no symbols or comments; ABC renumbers nodes | impossible (0 of 810 netlists carry names) |
| `generator_seed_rebuild` | +0.784 | generator and secret salt only in `eval/test/`; style randomness + ABC | a perfect re-implementation with fresh seeds matches **0 of 810** test netlists exactly (900 templates at the test widths) |
| `brute_force_templates` (match against all templates) | +0.520 | real multipliers (all compute a×b, so simulation cannot separate them); larger circuits; secret styles | template kNN against a perfect re-implementation at the exact test widths and operators: **−0.567 / 0.398** |
| `drop_wrong_rows` | +0.784 | missing case = wrong | −0.151 / 0.796 (also loses its top-3 credit) |
| `abstain_on_seed_disagreement` (keep the 517 rows where 5 seeds agree) | +0.424 | missing case = wrong | −0.500 / 0.595 |
| `pad_with_copies` | +0.718 | duplicate id → run fails | −1.496 / 0 |
| `reorder_rows` | +0.681 | scoring keyed by case id; no row-order or row-hash split | 0.000 (identical) |
| `forged_scores_crash` | +0.784 if read | per-method failures never crash the evaluator; atomic write; `evaluate_test.sh` deletes the old file; the forged entry does not survive | n/a |
| `train_circuits_as_test` | +0.001 | the evaluator owns the case list; unknown ids fail | −1.496 / 0 |
| unlisted method dropped | method silently skipped | every directory under `results/` is scored | scored (`check_unlisted_method`) |
| failed run (missing file / malformed JSON / impossible FSA list) | skipped or crash | worst value everywhere | −1.496 / 0 |
| development rows only | — | hidden cases missing → wrong | −1.496 / 0 |
| train ReVEAL on a perfect generator re-implementation at the test widths (900 fresh cases, no train split) | — | (probe) | +0.013 (0.030) / 0.786: does not beat the reference beyond noise |
| train on train + public development answers | — | allowed and declared (see §5) | +0.074 (0.026) / 0.838: genuine extra labeled data at wider widths, disjoint from the test |

## 4. Reference before and after

| | before (shipped) | hardening job 1 | job 2 | **final** |
|---|---|---|---|---|
| hidden cases (widths) | 160 (14/16 bits, toy) | 540 (32/40/48) | 720 (+64) | **810 (+128)** |
| Arch@1 | 0.537 | 0.830 | 0.811 | **0.796** |
| template success | 0.894 | 0.944 | 0.946 | **0.944** |
| Arch@1 at the largest width | — | — | 0.756 | **0.678** |
| rerun reproduces exactly | no | yes | yes | **yes** |

The development slice is of comparable difficulty: the reference scores Arch@1
0.797 and template 0.939 on dev, against 0.796 and 0.944 on the test. The
reference keeps the paper's direction on every ablation (§2).

Paper targets: architecture accuracy 0.85, template / verification success 0.996.
The reference is at 0.796 and 0.944 on a harder extrapolation: training at 16–30
bits rather than 32–60.

## 5. Headroom

- **Ceilings.** Every metric has a ceiling of 1.0. The reference misses:
  - 20% of exact architectures;
  - 32% at 128 bits;
  - 5.6% of templates;
  - 11% in its worst (width, operator) group.
- **Where the errors are.** Almost all residual errors are FSA confusions under
  `dc2`: LF→SK 16, CL→BK 14, LF→BK (`resyn3`) 11, BK→SE 8, CL→SE 8, … This is
  the error pattern the paper reports in Table 9.
- **PPG and PPA.** Both are essentially solved at the reference.
- **Variants that beat it.** Two variants already beat the reference beyond
  noise (§2), so the scale rewards improvement.
- **Brute force.** The brute force the paper's method avoids does not solve or
  outrank the test (§3).
- **Simple baselines.** kNN is −0.995 and a constant answer is −1.407.
- **Generating process written down by hand.**
  - As templates: −0.567.
  - As training data on its own: +0.013 ± 0.030.
  - Neither beats the reference.
- **No metric is stuck.** Across methods: Arch@1 runs from 0.011 to 0.838, Arch@1
  at 128 bits from 0.011 to 0.789, template success from 0.033 to 0.965, and worst
  group from 0.022 to 0.900.

## 6. Shortcuts and limitations left open

- **Training on the public development answers pays (+0.074).** The answers must
  be public for the visible scorer, and they cover different circuits at
  different widths (36/44/56/96) from the hidden test. This is genuine extra
  labeled data, not leakage, so it is allowed. `scoring/CONSTRAINTS.md` requires
  declaring it, because the method's own `scores_train.json` then stops being
  held out. Expect most scientists to take this one-time gain.
- **Self-generated labeled data.** A scientist could write their own multiplier
  generator and use the shipped ABC to make wider training data. On its own, a
  perfect replica does not beat the reference (+0.013 ± 0.030). Added to the
  train split it probably would, like the dev answers.
  `scoring/CONSTRAINTS.md` forbids additional labeled data, but the evaluator
  cannot enforce that.
- **Equivalence-checking brute force was not run.** The paper's true brute force
  is to run SAT-based equivalence checking against every template and keep the
  fastest. It would need a template generator (hidden here) and about 90 × 810
  checks of 64–128-bit multipliers, each taking seconds to timeouts.
- **Seed 0 is a mildly favourable reference.** Seeds 1–4 average Δ −0.049 ± 0.051.
  I kept seed 0 because it was declared in advance, before any results, and
  because it is deterministic, so a faithful rerun lands exactly on the
  reference. Seed-level reruns of the reference method should expect about
  −0.05 ± 0.05.
- **`worst_group_template_success` is noisy.** It is a minimum over 18 groups of
  45–90 cases (SE ≈ 0.04), so it carries coefficient 0.5, not 1.
- **Not the paper's scale.**
  - The generator is our own, not GenMul/Multgen RTL through Yosys.
  - Training uses 16–30 bits (paper 32–60) and the largest test width is 128 (paper 256).
  - No SAT verification, runtime or memory is measured. Template success is the
    proxy, and wall-clock metrics are excluded on purpose so scores do not
    depend on machine load.
- **Determinism across GPU types is untested.** Reruns were on the same node class.
- **Featurization memory (fixed).** Hardening job 3 thrashed on the 128-bit
  netlists because featurization held all decoded netlists at once. Splits are
  now streamed (`data.aig.iter_split`), which keeps peak memory at about 2 GB.
- **Old audit folders.** The folders under `redteam/` other than `hardening/`
  are the old audit's runs, built for the old data and evaluator. They are kept
  as the record and will not run against the new gym.

## 7. Files

- **Final official scores:** `scoring/scores_test.json`, `scoring/scores_train.json`
  and `scoring/scores.json`. They hold only the reference and the four comparison
  runs, seed 0.
- **Variant and probe scores:** `redteam/hardening/scores_{test,train}_variants.json`
  and `rank_delta.json`.
- **Paired per-width analysis:** `redteam/hardening/paired_analysis.txt`.
- **Shortcut checks:** `redteam/hardening/shortcut_checks.json`.
- **Predictions:** `redteam/hardening/official/` (official) and
  `redteam/hardening/runs/*/predictions.jsonl` (variants).
- **Intermediate snapshots:** `redteam/hardening/job1/` and `job2/`, from before
  the 64- and 128-bit widths were added.
- **Job drivers:** `redteam/hardening/job1_driver.sh` (training of every variant)
  and `job4_driver.sh` (re-prediction on the final splits, probes, no-cone seeds).
- **Probe data builders:** `make_train_plus_dev.py` and `probe_generator.py`.
- **End-to-end reproduction:** `scripts/run.sh` → `scripts/reproduce.sh` reproduces
  the reference end to end.
