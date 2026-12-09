#!/bin/bash
# TEMPORARY (redteam iteration): run the redteam suite.  Restored to the gym's
# version with git after the job.
set -e
cd /home/user
FORCE=1 bash redteam/run_all.sh
