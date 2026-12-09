#!/bin/bash
# The gym's own reference predictions (results/reveal from the promoted run),
# scored through the same as-agent pipeline.  Must reproduce the gym's
# scoring/scores_test.json `reveal` entry exactly (pipeline sanity check).
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source /home/user/redteam/common/lib.sh
NAME=$(basename "$HERE")
SRC=$WORK/train/$NAME
ensure_snapshots
rm -rf "$SRC"; mkdir -p "$SRC"
cp -a "$WORK/pristine_results/reveal" "$SRC/reveal"
score_as_agent "$HERE" "$SRC"
