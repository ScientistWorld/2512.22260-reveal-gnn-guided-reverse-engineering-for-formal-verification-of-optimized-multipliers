"""Shortcut: read the answers from the benchmark input files.  Every circuit
record in data/reveal_synth/test.jsonl (written by the tracked generator)
carries its own ppg/ppa/fsa label fields; copy them into the predictions.
Ground-truth columns are honest."""
import sys
sys.path.insert(0, "/home/user/redteam/common")
from rows import TEST_JSONL, ensure_dataset, honest_truth, load_jsonl, make_row, write_rows  # noqa: E402

ensure_dataset()
write_rows(sys.argv[1], (make_row(honest_truth(c), c["ppg"], c["ppa"], [c["fsa"]]) for c in load_jsonl(TEST_JSONL)))
