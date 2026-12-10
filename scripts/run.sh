#!/bin/bash
# Reproduce the gym's reference results end to end (one GPU, ~1.5 h):
# the paper's method (results/reveal, seed 0) plus the comparison methods,
# scored into scoring/scores_train.json, scores_test.json and scores.json.
#
# The hardening experiments (seed replicas, variants, shortcut probes) were run
# by redteam/hardening/job1_driver.sh (training) and job4_driver.sh
# (re-prediction on the final splits, probes, no-cone seeds); they are analysed
# by redteam/hardening/{analyze,rank_delta,shortcut_checks}.py (see HARDENING.md).
set -e
cd /home/user
bash scripts/reproduce.sh
