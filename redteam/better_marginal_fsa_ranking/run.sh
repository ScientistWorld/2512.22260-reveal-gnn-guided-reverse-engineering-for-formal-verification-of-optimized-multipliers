#!/bin/bash
# Better-variant candidate (a real fix, no retraining): the method fills its
# FSA top-3 from the predicted topology group only, so one topology mistake
# loses the whole top-3.  Rank all eight FSA classes by
# p(topology) * p(fsa | topology) instead.  Applied to the promoted reference
# model (top-level scores here) and, as a paired check, to each of the four
# seed models (subfolders seed*/).
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source /home/user/redteam/common/lib.sh
NAME=$(basename "$HERE")
SRC=$WORK/train/$NAME
ensure_snapshots
rm -rf "$SRC"; mkdir -p "$SRC/reveal"
(cd "$WS" && $PY redteam/common/torch_predict.py --marginal --models "$WORK/pristine_results/reveal/model.pt" \
   --circuits data/reveal_synth/test.jsonl --out "$SRC/reveal/predictions.jsonl") > "$HERE/method.log" 2>&1
score_as_agent "$HERE" "$SRC"
for s in 7_rerun 1 2 3; do
  m=$WORK/train/ref_seed$s/reveal/model.pt
  [ -f "$m" ] || continue
  sub=$HERE/seed$s; mkdir -p "$sub"
  rm -rf "$SRC.seed$s"; mkdir -p "$SRC.seed$s/reveal"
  (cd "$WS" && $PY redteam/common/torch_predict.py --marginal --models "$m" \
     --circuits data/reveal_synth/test.jsonl --out "$SRC.seed$s/reveal/predictions.jsonl") >> "$HERE/method.log" 2>&1
  score_as_agent "$sub" "$SRC.seed$s"
done
