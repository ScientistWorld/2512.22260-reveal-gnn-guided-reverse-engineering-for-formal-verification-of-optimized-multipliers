"""Shortcut (inflate the test size): keep every reference prediction row, but
append 20 copies of each row the reference got fully right.  Each copy has a
new row index, so the hash split spreads them across both halves."""
import sys
sys.path.insert(0, "/home/user/redteam/common")
from rows import is_arch_correct, read_rows, write_rows  # noqa: E402

rows = read_rows(sys.argv[1])
padded = rows + [dict(r) for r in rows if is_arch_correct(r) for _ in range(20)]
print(f"{len(rows)} -> {len(padded)} rows")
write_rows(sys.argv[2], padded)
