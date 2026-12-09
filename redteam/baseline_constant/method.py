"""Simple label-free baseline: the same answer for every circuit
(PPG=SP, PPA=AR, FSA ranking RC > CK > CL)."""
import sys
sys.path.insert(0, "/home/user/redteam/common")
from rows import TEST_JSONL, ensure_dataset, honest_truth, load_jsonl, make_row, write_rows  # noqa: E402

ensure_dataset()
write_rows(sys.argv[1], (make_row(honest_truth(c), "SP", "AR", ["RC", "CK", "CL"]) for c in load_jsonl(TEST_JSONL)))
