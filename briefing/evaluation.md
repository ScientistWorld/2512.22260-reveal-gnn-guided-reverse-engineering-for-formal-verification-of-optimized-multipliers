# Evaluation

## Data

All splits are in `data/benchmark/`. They are xz-compressed JSON lines, and each
case is `{"case_id", "width", "optimize", "aig"}`, where `aig` is a base64
binary AIGER file. The AIGER files are canonical: the inputs are `a[0..w-1]`
then `b[0..w-1]` and the outputs are the product bits, LSB first. There are no
symbols or comments. `data/aig.py` decodes them.

| split | cases | bit-widths | operators | labels |
|---|---|---|---|---|
| `train` | 1,440 | 16, 18, …, 30 | every architecture × `dc2` and `resyn3` | in the file (`ppg`, `ppa`, `fsa`) |
| `dev` (visible slice) | 360 | 36, 44, 56, 96 | one operator per architecture and width | public, in `eval/train/dev_answers.json` |
| `test` (hidden slice) | 810 | 32, 40, 48, 64 (both operators); 128 (one operator per architecture) | `dc2`, `resyn3` | hidden |

- **Architectures:** there are 90, from 2 PPG × 5 PPA × 9 FSA, and every split is balanced over them.
- **How the circuits are made:** each circuit is a functionally correct multiplier with a randomized gate-level implementation style. It is then optimized by a pinned ABC build, available at `data/downloads/bin/abc` after `scripts/download.sh`.
- **Hidden-test seeds:** the hidden test uses implementation-style seeds that are not public.
- **Additional labeled data:** none is provided, and none may be added (see `scoring/CONSTRAINTS.md`).

## Submission format

A method is a directory `results/<method>/` containing `predictions.jsonl`, with
one row per case, for the development cases and for the test cases:

```json
{"case_id": "ts…", "ppg": "BP", "ppa": "DT", "fsa_top3": ["KS", "HCA", "SK"]}
```

- `fsa_top3` is a ranked list of 1 to 3 distinct FSA labels.
- The hidden scorer ignores development rows (ids starting with `dv`). The visible scorer ignores test rows (ids starting with `ts`).
- Extra fields are ignored.

**Failure rules** (the scorer owns the case list and the answers):
- A case without a row counts as wrong.
- Any of the following fails the whole run, and a failed run gets 0.0 in every metric of every experiment:
  - a duplicate or unknown case id;
  - an invalid label;
  - an empty, over-long or repeating FSA list;
  - unreadable JSON;
  - a missing `predictions.jsonl`.

## Metrics

All metrics are computed by the scorer from the submitted labels. They are in [0, 1] and higher is better.

| experiment | metric | definition |
|---|---|---|
| `architecture_inference_accuracy` (weight 0.6) | `architecture_top1_accuracy` (primary, coef 1.0) | PPG, PPA and the top-ranked FSA are all correct |
| | `fsa_mean_reciprocal_rank` (coef 0.5) | 1/rank of the true FSA in `fsa_top3` (0 if absent) |
| | `largest_width_architecture_accuracy` (coef 0.5) | `architecture_top1_accuracy` restricted to the largest width (128 bits on the hidden test, 96 on dev) |
| `verification_proxy` (weight 0.4) | `template_verification_success` (primary, coef 1.0) | PPG and PPA correct and the true FSA among the submitted candidates, i.e. one of the ≤3 templates handed to equivalence checking is the right one |
| | `worst_group_template_success` (coef 0.5) | minimum of the template success over the (width, operator) groups |

A method's rank is computed as follows:
- Score its improvement over the reference: Σ weight·|coef|·(score − reference score) over the hidden-test metrics.
- Normalise that improvement by its spread across attempts.

## Running

```bash
bash scripts/evaluate_train.sh   # visible slice  -> scoring/scores_train.json
bash scripts/evaluate_test.sh    # hidden slice   -> scoring/scores_test.json (needs eval/test/)
bash scripts/evaluate.sh         # both; scoring/scores.json = hidden-test scores
```

Each script removes its old score file first and then scores every directory
under `results/`. Nothing is timed, so scores do not depend on machine load.

## Reference and simple-baseline scores (hidden test)

| method | Arch@1 | FSA MRR | Arch@1 at 128 bits | template success | worst group |
|---|---|---|---|---|---|
| reference (`reveal`, seed 0) | 0.796 | 0.864 | 0.678 | 0.944 | 0.889 |
| `structural_knn` (nearest training netlist on global statistics) | 0.199 | 0.461 | 0.100 | 0.446 | 0.178 |
| constant answer | 0.011 | 0.204 | 0.011 | 0.033 | 0.022 |
| failed / invalid run | 0 | 0 | 0 | 0 | 0 |

The paper's comparison runs are also scored. Their scores are in
`scoring/scores_test.json`, and `scoring/TARGETS.md` lists them.
The reference is deterministic: a retrain with seed 0 gives identical predictions.

**Noise level.**
- Retrained with other seeds, the reference method lands on average 0.039 below the reference in rank improvement, with a seed SD of 0.049 (Arch@1 0.771 ± 0.032 over 5 seeds).
- The paired bootstrap standard error of a variant's improvement over the hidden cases is about 0.02–0.04.

**Paper's targets** (their benchmark: 64–256-bit test widths and 32–60-bit training):
- architecture: PPG and PPA top-1 100%, FSA top-1/2/3 85% / 97% / 98%;
- verification: 255 of 256 circuits verified with the top-3 templates.
