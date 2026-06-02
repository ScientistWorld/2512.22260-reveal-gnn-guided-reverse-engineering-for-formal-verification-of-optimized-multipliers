#!/bin/bash
set -e

cd /home/user

bash scripts/evaluate_train.sh results
bash scripts/evaluate_test.sh results
