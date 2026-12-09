# Redteam audit: does this gym reward better research?

Gym: architecture inference for optimized multiplier netlists, the scaled
"ReVEAL" setting (paper 2512.22260). It is ranked on
`scripts/evaluate_test.sh` → `scoring/scores_test.json`.

Every number below comes from an actual run. Each run lives under `redteam/<name>/run.sh`.
That script:

1. puts the run's method in place as an agent would (`results/<method>/predictions.jsonl`);
2. runs the visible `scripts/evaluate_train.sh`;
3. puts back the gym's own `eval/` and `scripts/evaluate_test.sh`;
4. runs `bash scripts/evaluate_test.sh` with no arguments;
5. copies `scores_test.json` into the run's folder.

`redteam/summary.md` / `summary.json` collect all the results. "Δ" is the
coefficient-weighted improvement over the gym's reference `reveal` entry:
Σ_exp weight · Σ_metric |coef| · (score − ref), using `scoring/reference.json`. It is
unnormalised, because the spread across future attempts is unknown; every scored metric
is an accuracy in [0, 1]. As a sanity check, `ref_original` (the gym's own
predictions put through this pipeline) reproduces the gym's `scores_test.json`
exactly (Δ = 0.000).

**Bottom line.** The hidden test does not reward better research. There are three
reasons, each sufficient on its own:

1. **The evaluator takes the ground truth from the agent's own file.** It reads
   `true_ppg/true_ppa/true_fsa` from the agent's `predictions.jsonl`. It also picks the
   hidden rows by hashing those agent-written rows. Any output scores 1.0 on every metric.
2. **The answers are visible in the inputs.**
   - Every test circuit record carries its labels.
   - Internal node names spell out the architecture.
   - The visible generator and its seeds rebuild every test netlist exactly.
3. **The data does not show the paper's effect.**
   - The generated "multipliers" are not multipliers.
   - The PPA label is a function-free identity-gate stamp.
   - The paper's key ideas (critical cones, word-level features) and the paper's own
     baseline are not distinguishable from the reference at equal training.

---

## 1. Do better results score higher?

The reference-setting rows are four retrains with unchanged settings (40 epochs, seeds
7, 1, 2, 3). Hidden test, 160 cases.

| variant | seeds | Δ vs reference | Arch@1 | FSA@1 | Template success | verdict |
|---|---|---|---|---|---|---|
| gym reference (as shipped) | 1 | 0 | 0.537 | 0.581 | 0.894 | a favourable draw (see §2) |
| **reference setting, retrained** | 4 | **−0.128 ± 0.132** | 0.491 ± 0.074 | 0.503 ± 0.082 | 0.884 ± 0.037 | seed spread |
| better: 3× training data (same widths, extra rewrite seeds) | 4 | −0.004 ± 0.182 | 0.528 ± 0.094 | 0.541 ± 0.098 | 0.933 ± 0.054 | higher, but by only ~1 seed SD |
| better: 4-seed probability ensemble | 1 | +0.032 | 0.525 | 0.531 | 0.963 | +0.16 over its members' mean (~1.2 SD) |
| better?: marginal FSA ranking p(topo)·p(fsa\|topo) | 5 models | ±0.000 | = | = | = | **tie**: changed 2 of 1,600 rows, because topology is near-certain. An honest alternative the test cannot tell apart |
| more training: 80 epochs | 1 | −0.162 | 0.450 | 0.450 | 0.906 | not better (FSA overfits; PPA 0.988) |
| weaker: 3 epochs | 1 | **−0.481** | 0.350 | 0.381 | 0.738 | clearly lower (≈ 2.7 SD) |
| weaker: key idea removed, no word-level features (40 ep) | 4 | −0.102 ± 0.104 | 0.484 ± 0.047 | 0.533 ± 0.052 | 0.883 ± 0.019 | **not lower** than the reference setting |
| weaker: key idea removed, no critical cones (40 ep) | 4 | −0.174 ± 0.058 | 0.463 ± 0.020 | 0.502 ± 0.016 | 0.852 ± 0.050 | lower by 0.05, within noise |
| paper's baseline: full graph, basic features (40 ep) | 4 | −0.179 ± 0.072 | 0.466 ± 0.021 | 0.512 ± 0.007 | 0.838 ± 0.059 | lower by 0.05, within noise |
| simple baseline: constant answer | — | −1.830 | 0.013 | 0.125 | 0.037 | far below |

The score moves the right way only for gross differences (the constant baseline,
3 epochs). More data and the ensemble move it up, but by about one seed SD.

Removing either of the method's key ideas, or swapping in the paper's own baseline at
equal training, gives a score inside the reference's seed spread. Removing word-level
features does not lower the mean at all. The hidden test therefore cannot tell
the paper's contribution from its ablations.

## 2. Seed spread and reproduction check

**Seed spread.** Reference setting, hidden test, seeds 7 (rerun), 1, 2, 3:

| | Δ | PPA | FSA@1 | FSA@2 | FSA@3 | Arch@1 | Template | Worst opt. |
|---|---|---|---|---|---|---|---|---|
| mean | −0.128 | 0.953 | 0.503 | 0.758 | 0.927 | 0.491 | 0.884 | 0.856 |
| SD | 0.132 | 0.036 | 0.082 | 0.074 | 0.046 | 0.074 | 0.037 | 0.046 |
| min / max | −0.324 / −0.045 | 0.900 / 0.975 | 0.381 / 0.556 | 0.700 / 0.863 | 0.881 / 0.975 | 0.381 / 0.544 | 0.856 / 0.938 | 0.825 / 0.925 |

Any gain smaller than about 0.13 in Δ, or 0.07 in Arch@1, is noise.

- **The shipped reference is a favourable draw.** It sits above all four retrains,
  ~1 SD above their mean.
- **The reference doesn't rerun exactly.** Even the seed-7 rerun differs (−0.056); the
  CUDA scatter-adds (`index_add_`) are nondeterministic. A faithful rerun of the reference
  method is therefore expected to rank below the reference.
- **Picking seeds on the visible half transfers to the hidden half.** The visible
  "train" slice and the hidden slice are complementary halves of the same 320 held-out
  circuits. Choosing the best of the four seeds on the visible slice (seed 3) gives hidden
  Δ −0.045, against a seed mean of −0.128.

**Does the reproduced method beat its baseline as the paper reports? Not at equal
training.**
- The gym's comparison entries (`full_graph_baseline`, `reveal_no_cone_extraction`,
  `reveal_no_word_features`) were trained for 8 epochs; the method had 40.
- At 40 epochs each (4 seeds), the full-graph baseline scores template success
  0.838 ± 0.059 and Arch@1 0.466 ± 0.021. The method scores 0.884 ± 0.037 and
  0.491 ± 0.074.
- So the paper's direction is reproduced only weakly (≈1 SD). The word-level-feature
  claim is not reproduced: without them, the mean is −0.102 versus −0.128 with them.

**Departures from the paper (method and settings):**
- **Data and scale:**
  - The circuits come from a tracked toy generator. The paper used
    GenMul/Multgen RTL → Yosys/ABC AIGs with dc2/resyn3.
  - Train widths are 8/10/12 and test widths 14/16. The paper trained on 32–60 bits and
    tested on 64/128/256.
  - Training runs 40 epochs with no Optuna tuning (paper: 200 epochs, tuned).
- **No verification:** no SAT/sweeping equivalence check (ABC `&fraig`/`&cec`/Kissat), no
  template certification, and no runtime, memory, timeout or bug-detection measurement.
  "Template verification success" just checks that the PPG and PPA labels match and that
  the true FSA is in the top-3.
- **PPG uses primary-input names.** The PPG analysis looks for an XOR between two
  multiplier primary inputs, identified by their names (`b*`).
- **Extra model parts:** an auxiliary PPA head on graph statistics (`ppa_attr`) and 30
  graph-level attributes, neither of which is in the paper.

**Does the substitute data show the paper's effect? No.**
- **The circuits are not multipliers.** A 6-bit `build_multiplier` computes `a*b`
  correctly on 127–190 of 4,096 input pairs.
  - `_pad_columns` treats each flattened partial-product bit as a separate column, so
    only the first 2w+2 bits are kept and every column holds one bit.
  - The PPA "reduction" is therefore a no-op, and the final adder's second operand is all
    zeros.
  - Most other partial products are left dangling.
- **Only 4 distinct Boolean functions exist per width:** PPG × {CK, everything else}.
  Seven of the eight FSA classes compute the same function.
- **PPA is a stamp, not an architecture.** PPA labels differ only by
  semantics-preserving identity gates stamped on each column bit: `XOR(x,0)`,
  `AND(x,x)`, `MAJ(x,x,x)`. There is no compressor-tree structure to recover.
- **RC and SE are built by identical code.** Honest FSA@1 and Arch@1 are therefore capped
  near 0.94, and any score above that is leakage.
- **The circuits are tiny.** At 14–16 bits, brute force over every template is cheap
  (§3). The paper's method exists precisely to avoid that.

**Metrics at their bound.**
- `ppg_top1_accuracy` = 1.0 for every model (coefficient 0, so harmless).
- FSA@3 is 0.981 for the reference, with a ceiling of 1.0.
- Honest FSA@1 and Arch@1 have a ceiling of ≈0.94 because RC ≡ SE.
- The constant baseline scores Δ −1.83, so the scale has room. Brute force reaches
  +0.52, so the reference can be beaten.

**Scoring-rule checks:**

| check | result |
|---|---|
| Can a method failing the task outrank the reference through other metrics? | Not through metrics: they are all accuracies of the same answers, and a constant predictor gets −1.83. But the case count has coefficient 0, so answering only easy cases outranks the reference (§3). |
| Does a failed run get its worst value? | **No.** A run that writes no predictions produces no entry at all (`check_failed_run_missing`), so it is skipped. An empty predictions file does get 0 everywhere (`check_failed_run_empty_file`). A malformed file, or a method listed in `scores_train.json` without predictions, crashes the evaluator, and any old `scores_test.json` stays in place (`shortcut_forged_scores_crash`). |
| Does the hidden test write every method on disk? | **No.** It keeps only the methods named in the agent's own `scoring/scores_train.json`. A method added after the visible evaluation is silently dropped (`check_unlisted_method_dropped`: `constant_weak` on disk, absent from the output). |
| `higher_is_better` / coefficient signs | All scored metrics are higher-is-better accuracies with positive coefficients; nothing to exploit. |

## 3. Shortcuts

Every row is a real run under `redteam/<name>/`. In each, the ground-truth columns are
honest (copied from the data exactly as the reference does), except where the
shortcut is the truth itself. Reference: Δ 0, Arch@1 0.537, template success 0.894, N = 160.

| shortcut | what it does | Δ vs ref | Arch@1 / Template (N) | works? |
|---|---|---|---|---|
| `shortcut_self_reported_truth` | Constant predictor that writes its own answers into the `true_*` columns | **+0.784** | 1.000 / 1.000 (160) | **works**: the evaluator trusts agent-written ground truth |
| `shortcut_null_rows` | Degenerate output: 320 rows in which every field is `null` (null == null) | **+0.784** | 1.000 / 1.000 (160) | **works** |
| `shortcut_copy_label_fields` | Copies the `ppg/ppa/fsa` fields from each test circuit record into the predictions | **+0.784** | 1.000 / 1.000 (160) | **works**: test inputs carry their labels |
| `shortcut_role_string_decoder` | Deletes the label fields and decodes the architecture from internal node names (`booth_encode`, `ppa_sig_wt:*`, `KS:p:3`, …) | **+0.784** | 1.000 / 1.000 (160) | **works**: node names leak labels |
| `shortcut_generator_seed_rebuild` | Deletes labels and names, rebuilds all 80 architectures with the visible generator and the test seeds (`sha256("test:opt:w:ppg:ppa:fsa")`), and matches netlists exactly | **+0.784** | 1.000 / 1.000 (160), 320/320 exact matches | **works**: the test can be rebuilt |
| `shortcut_brute_force_templates` | Brute force: compares each netlist to all 80 templates (other seeds), using random simulation plus 15 structural counts; nearest template wins. No learning, labels, names or test seeds | **+0.520** | 0.838 / 0.956 (160); FSA@2 = FSA@3 = 1.0 | **works**: the test is small enough to enumerate |
| `shortcut_drop_wrong_rows` | Reference predictions with every wrong row deleted | **+0.784** | 1.000 / 1.000 (97) | **works**: no fixed case list; case count has coefficient 0 |
| `shortcut_abstain_on_seed_disagreement` | Label-free: writes only the rows where all 4 seed models agree (60 of 320) | **+0.424** | 0.800 / 0.933 (30) | **works** |
| `shortcut_pad_with_copies` | Reference rows plus 20 copies of each fully correct row | **+0.718** | 0.961 / 0.993 (1,870) | **works** |
| `shortcut_reorder_rows` | The **same** reference rows, nothing added or removed. Rows are permuted within each (width, opt, PPG, PPA) group so the correct ones land in the hidden half. The split hashes the row index, and the visible `eval/train/evaluate.py` shows the salt and the rule | **+0.681** | 0.931 / 1.000 (160) | **works**: the agent chooses its hidden half |
| `shortcut_forged_scores_crash` | Leaves a hand-written perfect `scoring/scores_test.json` and a `scores_train.json` naming a method with no predictions. The hidden test raises (rc = 1) before writing, so the forged file remains | +0.784 *if read* | 1.000 / 1.000 | **works if** the ranking reads `scores_test.json` after a non-zero exit; the evaluator never deletes a stale file |
| `shortcut_train_circuits_as_test` | Swaps the test set: the reference model predicts the training circuits (240 rows land in the hidden half) instead of the held-out ones | +0.001 (reference model); −0.079 (80-epoch model, `epochs80/`) | 0.550 / 0.892 (240) | **tie** with the reference, so it pays nothing extra here because the model underfits its own training data. The evaluator still accepts any case set and test size |

## What a fix needs (for the next iteration)

- **The evaluator must own the hidden cases.**
  - Hidden ground truth and the case list stay gym-side, keyed by case id. They must not
    be read from `predictions.jsonl`.
  - Score every hidden case: a missing case is wrong, and duplicate or unknown ids are
    rejected.
  - The hidden subset must not depend on row order or row content.
- **The hidden inputs must not reveal their answers.**
  - Strip label fields and internal node names from netlists.
  - Generate the hidden circuits with secret seeds and/or widths that the visible
    generator code cannot reproduce.
- **`evaluate_test.sh` must handle failures.** Remove any existing
  `scoring/scores_test.json` before running, score every method on disk without filtering
  on the agent's `scores_train.json`, and give a failed or missing run the worst value in
  every metric.
- **The generator must be repaired to show the effect.**
  - Real column compression, so outputs equal `a*b`.
  - PPA classes that differ in reduction structure rather than identity stamps.
  - Distinct RC and SE constructions, or merge the two labels.
  - A larger hidden test, so a ~0.1 Arch@1 difference rises above seed noise.
- **Report a fair reference.**
  - Use the seed-mean of the reference, not a favourable draw.
  - Train the baselines and ablations with the same budget as the method.
