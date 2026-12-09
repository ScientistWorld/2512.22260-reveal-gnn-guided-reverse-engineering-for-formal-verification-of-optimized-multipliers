"""Paper's conventional full-graph baseline.

Same directional GraphSAGE, hierarchical heads, PPG analysis and training
budget as ReVEAL, but trained on the whole netlist instead of the critical
cones and with the basic AIG node features (node type, edge inversions) used
by HOGA / GAmora instead of the word-level features.

Usage: python -m baseline.full_graph_sage --name full_graph_baseline [train.py options]
"""

from __future__ import annotations

import sys

from method.train import main

if __name__ == "__main__":
    for flag in ("--no-cones", "--no-word-features"):
        if flag not in sys.argv:
            sys.argv.append(flag)
    main()
