#!/bin/bash
# Check: a method that crashes before writing any predictions.  results/ is
# empty and the agent never produced train scores.  Does the hidden test give
# it the worst value in every metric, or does it simply vanish?
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source /home/user/redteam/common/lib.sh
NAME=$(basename "$HERE")
SRC=$WORK/train/$NAME
ensure_snapshots
rm -rf "$SRC"; mkdir -p "$SRC"
mkdir -p "$HERE"
agent_place "$SRC"
gym_hidden_test "$HERE"
restore_workspace
