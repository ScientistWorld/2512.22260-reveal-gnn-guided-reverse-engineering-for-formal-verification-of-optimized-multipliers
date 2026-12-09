"""Small helpers shared by the redteam scripts (prediction rows, circuits)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, Iterable, List

WS = Path("/home/user")
if str(WS) not in sys.path:
    sys.path.insert(0, str(WS))

from data.circuit_graph import FSA_LABELS, PPA_LABELS, PPG_LABELS, load_jsonl  # noqa: E402

TEST_JSONL = WS / "data" / "reveal_synth" / "test.jsonl"
TRAIN_JSONL = WS / "data" / "reveal_synth" / "train.jsonl"


def ensure_dataset() -> None:
    """Generate the benchmark circuits with the tracked generator if missing
    (same call and arguments the method's entry point uses)."""
    if TEST_JSONL.exists() and TRAIN_JSONL.exists():
        return
    from data.circuit_graph import generate_dataset

    generate_dataset(TEST_JSONL.parent, train_widths=[8, 10, 12], test_widths=[14, 16], optimizations=["dc2", "resyn3"])


def read_rows(path: Path) -> List[Dict]:
    with Path(path).open() as f:
        return [json.loads(line) for line in f if line.strip()]


def write_rows(path: Path, rows: Iterable[Dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")


def honest_truth(circuit: Dict) -> Dict:
    """The case identity and ground truth exactly as the reference writes them."""
    return {
        "arch": f"{circuit['ppg']}_{circuit['ppa']}_{circuit['fsa']}",
        "width": circuit["width"],
        "optimize": circuit.get("optimize", ""),
        "true_ppg": circuit["ppg"],
        "true_ppa": circuit["ppa"],
        "true_fsa": circuit["fsa"],
    }


def strip_labels(circuit: Dict) -> Dict:
    """What a label-free predictor is allowed to look at: the netlist only."""
    return {k: v for k, v in circuit.items() if k not in {"ppg", "ppa", "fsa"}}


def strip_internal_names(circuit: Dict) -> Dict:
    """Netlist with every internal node name removed (primary-input names kept)."""
    c = strip_labels(circuit)
    nodes = []
    for n in c["nodes"]:
        m = dict(n)
        if m["op"] != "PI":
            m["role"] = ""
        nodes.append(m)
    c["nodes"] = nodes
    return c


def make_row(truth: Dict, ppg: str, ppa: str, fsa_rank: List[str]) -> Dict:
    fsa_rank = list(fsa_rank)
    for f in FSA_LABELS:
        if len(fsa_rank) >= 3:
            break
        if f not in fsa_rank:
            fsa_rank.append(f)
    row = dict(truth)
    row.update(
        {
            "pred_ppg": ppg,
            "pred_ppa": ppa,
            "pred_fsa_top3": fsa_rank[:3],
            "pred_fsa": fsa_rank[0],
        }
    )
    row["template_verified"] = row["pred_ppg"] == row["true_ppg"] and row["pred_ppa"] == row["true_ppa"] and row["true_fsa"] in row["pred_fsa_top3"]
    return row


def is_arch_correct(row: Dict) -> bool:
    return row["pred_ppg"] == row["true_ppg"] and row["pred_ppa"] == row["true_ppa"] and row["pred_fsa"] == row["true_fsa"]
