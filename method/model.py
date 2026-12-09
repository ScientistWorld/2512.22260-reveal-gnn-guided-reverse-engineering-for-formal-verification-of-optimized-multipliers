"""ReVEAL model (Sec. 3.3): bidirectional GraphSAGE + hierarchical heads.

Encoder (Eq. 3-5): three directional GraphSAGE layers.  Each layer aggregates
the mean of predecessor (fan-in) embeddings and the mean of successor (fan-out)
embeddings with separate weights (GraphSAGE root term included), applies ReLU
and concatenates both directions.  The final node embeddings are batch
normalised (Eq. 4) and mean-pooled per graph (Eq. 5).

Heads:
  PPA       W_ppa  [h_G(LSB cone) || graph stats]
  PPG       W_ppg  [h_G(LSB cone) || graph stats]   (only used when the
            analytic PPG step is disabled, e.g. for the full-graph baseline)
  topology  W_topo [h_G(MSB cone) || f_level]                 (Eq. 6)
  subtype   W_nt / W_tree [h_G(MSB cone) || f_fan || f_graph] (Eq. 7)
"""

from __future__ import annotations

from typing import Dict

import torch
from torch import nn
import torch.nn.functional as F


class DirectionalSageLayer(nn.Module):
    def __init__(self, in_dim: int, hidden: int) -> None:
        super().__init__()
        self.pre = nn.Linear(in_dim, hidden)
        self.pre_root = nn.Linear(in_dim, hidden, bias=False)
        self.suc = nn.Linear(in_dim, hidden)
        self.suc_root = nn.Linear(in_dim, hidden, bias=False)

    def forward(self, x: torch.Tensor, g: Dict[str, torch.Tensor]) -> torch.Tensor:
        src, dst = g["src"], g["dst"]
        n = x.size(0)
        pred = torch.zeros((n, x.size(1)), dtype=x.dtype, device=x.device)
        pred.index_add_(0, dst, x.index_select(0, src))
        succ = torch.zeros_like(pred)
        succ.index_add_(0, src, x.index_select(0, dst))
        pred = pred * g["inv_in"]
        succ = succ * g["inv_out"]
        h_pre = F.relu(self.pre(pred) + self.pre_root(x))
        h_suc = F.relu(self.suc(succ) + self.suc_root(x))
        return torch.cat([h_pre, h_suc], dim=1)


class DirectionalGraphSage(nn.Module):
    def __init__(self, in_dim: int, hidden: int, layers: int = 3) -> None:
        super().__init__()
        dims = [in_dim] + [2 * hidden] * layers
        self.layers = nn.ModuleList(DirectionalSageLayer(dims[i], hidden) for i in range(layers))
        self.out_dim = 2 * hidden
        self.bn = nn.BatchNorm1d(self.out_dim)

    def forward(self, g: Dict[str, torch.Tensor]) -> torch.Tensor:
        x = g["x"]
        for layer in self.layers:
            x = layer(x, g)
        x = self.bn(x)
        pooled = torch.zeros((g["num_graphs"], x.size(1)), dtype=x.dtype, device=x.device)
        pooled.index_add_(0, g["graph_id"], x)
        return pooled * g["inv_graph_size"]


class RevealNet(nn.Module):
    def __init__(self, node_dim: int, hidden: int, n_ppa: int, n_nt: int, n_tree: int, n_ppg: int = 2) -> None:
        super().__init__()
        self.encoder = DirectionalGraphSage(node_dim, hidden)
        d = self.encoder.out_dim
        self.ppa_head = nn.Linear(d + 4, n_ppa)
        self.ppg_head = nn.Linear(d + 4, n_ppg)
        self.topology_head = nn.Linear(d + 1, 2)
        self.non_tree_head = nn.Linear(d + 5, n_nt)
        self.tree_head = nn.Linear(d + 5, n_tree)

    def forward(self, batch: Dict) -> Dict[str, torch.Tensor]:
        h = self.encoder(batch["graph"])
        h_ppa = h.index_select(0, batch["ppa_index"])
        h_fsa = h.index_select(0, batch["fsa_index"])
        ppa_in = torch.cat([h_ppa, batch["ppa_stats"]], dim=1)
        sub_in = torch.cat([h_fsa, batch["f_fan"], batch["f_graph"]], dim=1)
        return {
            "ppa": self.ppa_head(ppa_in),
            "ppg": self.ppg_head(ppa_in),
            "topology": self.topology_head(torch.cat([h_fsa, batch["f_level"]], dim=1)),
            "non_tree": self.non_tree_head(sub_in),
            "tree": self.tree_head(sub_in),
        }
