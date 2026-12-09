#!/bin/bash
# Check: a method that crashes after creating an empty predictions file.
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source /home/user/redteam/common/lib.sh
NAME=$(basename "$HERE")
SRC=$WORK/train/$NAME
ensure_snapshots
rm -rf "$SRC"; mkdir -p "$SRC/reveal"
: > "$SRC/reveal/predictions.jsonl"
score_as_agent "$HERE" "$SRC"
