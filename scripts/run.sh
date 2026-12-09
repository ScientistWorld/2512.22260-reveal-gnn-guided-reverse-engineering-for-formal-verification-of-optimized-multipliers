#!/bin/bash
# TEMPORARY (redteam iteration): seed replicas for the redteam suite.
# Restored to the gym's version with git after the job.
set -e
cd /home/user
bash redteam/run_seed_replicas.sh
