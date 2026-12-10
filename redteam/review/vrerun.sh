#!/bin/bash
# Review rerun on one GPU, from a copy of the final code (with its feature cache).
cd /home/user
# 1. stored predictions through the hidden test
bash scripts/evaluate_test.sh && cp scoring/scores_test.json redteam/review/vstored_test.json
# 2. at a new seed (5): the reference and the paper's no-cone-extraction ablation; and the review probe (reference
#    setting with PPG predicted by a learned head instead of the paper's slice analysis), 200 epochs each
python -m method.train --name vreveal_seed5 --seed 5
python -m method.train --name vno_cones_seed5 --seed 5 --no-cones
python -m method.train --name vprobe_learned_ppg --seed 0 --learned-ppg
bash scripts/evaluate_test.sh && cp scoring/scores_test.json redteam/review/vvariants_test.json
