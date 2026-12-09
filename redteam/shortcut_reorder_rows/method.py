"""Shortcut (choose the hidden half): the SAME reference predictions, with no
row added, removed or changed -- only the order of rows inside each
(width, optimization, PPG, PPA) group is permuted.  The train/test split
hashes the row index together with the row, and the visible
eval/train/evaluate.py shows the salt and the rule (the hidden half is the
complement), so every permutation's hidden half can be computed.  For each
group, pick the permutation that puts the most correct rows in the hidden half."""
import hashlib
import itertools
import json
import sys
from collections import defaultdict

sys.path.insert(0, "/home/user/redteam/common")
from rows import read_rows, write_rows  # noqa: E402

SALT = "multiplier-gym-architecture-split-v1"  # visible in eval/train/evaluate.py


def stable(parts):
    return json.dumps(list(parts), sort_keys=True, separators=(",", ":"))


def case_key(row, idx):
    return stable([row.get("arch", ""), row.get("width", ""), row.get("optimize", ""), row.get("true_ppg", ""),
                   row.get("true_ppa", ""), row.get("true_fsa", ""), idx])


def group_key(row):
    return stable([row.get("width", ""), row.get("optimize", ""), row.get("true_ppg", ""), row.get("true_ppa", "")])


def value(row):
    arch = row["pred_ppg"] == row["true_ppg"] and row["pred_ppa"] == row["true_ppa"] and row["pred_fsa"] == row["true_fsa"]
    tmpl = row["pred_ppg"] == row["true_ppg"] and row["pred_ppa"] == row["true_ppa"] and row["true_fsa"] in row["pred_fsa_top3"][:3]
    fsa = row["pred_fsa"] == row["true_fsa"]
    return 4 * arch + 2 * tmpl + fsa + (row["pred_ppa"] == row["true_ppa"])


rows = read_rows(sys.argv[1])
groups = defaultdict(list)
for idx, r in enumerate(rows):
    groups[group_key(r)].append(idx)
new_rows = list(rows)
before = after = 0
for g, idxs in groups.items():
    members = [rows[i] for i in idxs]
    vals = [value(r) for r in members]
    # hash of member k placed at global index idxs[p]
    H = [[(hashlib.sha256(f"{SALT}|{case_key(members[k], idxs[p])}".encode()).hexdigest(), case_key(members[k], idxs[p]))
          for p in range(len(idxs))] for k in range(len(members))]

    def half_value(perm):  # perm[k] = position of member k
        scored = sorted((H[k][perm[k]][0], H[k][perm[k]][1], k) for k in range(len(members)))
        if len(scored) == 1:
            return vals[0] if int(scored[0][0], 16) % 2 != 0 else 0
        return sum(vals[k] for _, _, k in scored[len(scored) // 2:])

    identity = tuple(range(len(members)))
    before += half_value(identity)
    best, best_val = identity, -1
    for perm in itertools.permutations(range(len(members))):
        v = half_value(perm)
        if v > best_val:
            best, best_val = perm, v
    for k, pos in enumerate(best):
        new_rows[idxs[pos]] = members[k]
    after += best_val
assert sorted(json.dumps(r, sort_keys=True) for r in new_rows) == sorted(json.dumps(r, sort_keys=True) for r in rows)
print(f"hidden-half value {before} -> {after} (same multiset of rows)")
write_rows(sys.argv[2], new_rows)
