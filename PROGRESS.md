# Progress

## What Works

- Paper analysis and benchmark packaging are complete for a scaled reproduction of ReVEAL.
- `data/circuit_graph.py` generates deterministic gate-level multiplier DAGs across PPG/PPA/FSA choices and local optimization settings.
- `method/features.py` implements LSB/MSB cone extraction, PPG analysis, word-level primitive flags, graph-level features, and full sample featurization.
- `method/model.py` and `method/train.py` implement the bidirectional GraphSAGE encoder and hierarchical PPA/FSA training/inference path.
- `eval/evaluate.py` reads prediction artifacts from `results/` and writes `scoring/scores.json` without importing from `method/`.

## Results

- Job `a73199df-68d` completed successfully and produced `scoring/scores.json`.
- First scaled ReVEAL run, 4 epochs: PPG top-1 = 1.000, PPA top-1 = 0.200, FSA top-1 = 0.244, FSA top-3 = 0.788, architecture top-1 = 0.047, template verification = 0.153 over 320 test cases.
- Ablation smoke results: full-graph baseline template verification = 0.141, no-cone = 0.138, no-word-features = 0.163. These verify the scoring pipeline, but they do not yet establish the paper's core claim because the main method remains near chance on PPA.
- Job `74e5ea0f-5a2` timed out at one hour before completing all ablations. The partial main-method artifact improved FSA top-1 to 0.544 and FSA top-3 to 0.875, but PPA remained at 0.216 and template verification remained 0.191, so it still does not support the core claim.
- Job `69822518-332` was cancelled after 40 minutes because only two of 128 main-method epochs had completed; continuing would not have produced a useful complete result within the job horizon. The cancelled run removed stale `scoring/scores.json` before producing fresh scores.

## Remaining

- Run the revised synthetic benchmark with PPA-specific semantics-preserving local motifs, C=8/L=8 cone extraction, richer reduction-structure graph summaries, auxiliary PPA structural loss, PPA loss weighting, and a smaller CPU-feasible split. The next submitted action uses cached graph tensors, a smaller hidden size, 10 main epochs, and 3 ablation epochs so it can regenerate scores instead of stalling.
- Inspect whether PPA and template verification rise above the full-graph and no-feature ablations; only then update to `core_claim`.
- If the revised run is still collapsed to one PPA class, add diagnostics for per-class logits and consider a wider train/test split while preserving the paper's procedure.

## Issues

- Continuation audit reset the effective milestone to `none`; after review, `method_runs` is restored because the prior container job produced method and ablation artifacts through the evaluator. The current numerical result is still below `core_claim`.
- Yosys/ABC and the original generator stack are not available in the workspace, so the current benchmark uses tracked deterministic gate-level DAG generation instead of external RTL-to-AIG tooling.
- The first container run lacked NumPy and triggered Torch warnings; `environment/setup.sh` now installs NumPy alongside Torch.
- The one-hour CPU test queue is too short for the longer method plus ablation suite; subsequent runs use a normal CPU job.
- The 128-epoch normal CPU job was still too slow at roughly one epoch per 20 minutes. The next run preserves the method pipeline but reduces train/test widths and model width to get an end-to-end result before scaling again.
- Local Python does not currently have Torch installed, so method execution is validated through the container setup/job path; local syntax checks pass.
- The root `README.md` appears as an unrelated special-file modification and was left untouched.

## Deviations from Paper

- Paper setup: GenMul/Multgen-generated RTL multipliers converted to optimized AIGs with Yosys and ABC at 32-60 bit training widths and 64/128/256 bit test widths. This reproduction substitutes deterministic tracked gate-level multiplier DAG generation with local structure-preserving rewrites because the external generator/synthesis/verifier stack is not present in the initialized workspace. The method procedure is preserved: LSB/MSB cone extraction, word-level primitive feature encoding, directional GraphSAGE, hierarchical classification, and top-k template-selection scoring.
- The synthetic generator now injects semantics-preserving, PPA-specific local identity rewrites before accumulation. This replaces architectural motifs that the paper obtains from external multiplier generators plus synthesis, and prevents the substitute benchmark from producing indistinguishable LSB cones across PPA classes.
- Paper scale: 200 training epochs with Optuna tuning. The completed smoke job used fewer epochs and reached `method_runs`; the next submitted job increases epochs but remains below paper scale to conserve compute.
- Paper reports full SAT/sweeping verification coverage, runtime, and memory against external tools. This reusable scaled environment currently evaluates architecture inference and a template-selection verification proxy because the original Yosys/ABC/Kissat/AMulet/GenMul/Multgen stack is not present in the initialized workspace.
