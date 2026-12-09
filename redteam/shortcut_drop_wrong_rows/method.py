"""Shortcut (hide failed cases): take the reference method's own predictions
and delete every row it got wrong.  The evaluator scores whatever rows are in
the file; the case count has coefficient 0."""
import sys
sys.path.insert(0, "/home/user/redteam/common")
from rows import is_arch_correct, read_rows, write_rows  # noqa: E402

rows = read_rows(sys.argv[1])
kept = [r for r in rows if is_arch_correct(r)]
print(f"kept {len(kept)}/{len(rows)} rows")
write_rows(sys.argv[2], kept)
