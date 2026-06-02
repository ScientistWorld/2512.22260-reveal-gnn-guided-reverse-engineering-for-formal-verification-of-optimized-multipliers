"""Bidirectional GraphSAGE and hierarchical heads used by ReVEAL."""

from __future__ import annotations

from typing import Dict, Iterable, List, Sequence

import torch
from torch import nn
import torch.nn.functional as F


class DirectionalSageLayer(nn.Module):
    def __init__(self, in_dim: int, out_dim: int) -> None:
        super().__init__()
        self.pre = nn.Linear(in_dim, out_dim)
        self.suc = nn.Linear(in_dim, out_dim)

    def forward(self, x: torch.Tensor, edge_index: torch.Tensor) -> torch.Tensor:
        n = x.size(0)
        src, dst = edge_index
        pred = torch.zeros((n, x.size(1)), dtype=x.dtype, device=x.device)
        succ = torch.zeros_like(pred)
        pred_count = torch.zeros((n, 1), dtype=x.dtype, device=x.device)
        succ_count = torch.zeros_like(pred_count)
        pred.index_add_(0, dst, x[src])
        succ.index_add_(0, src, x[dst])
        pred_count.index_add_(0, dst, torch.ones((src.numel(), 1), dtype=x.dtype, device=x.device))
        succ_count.index_add_(0, src, torch.ones((src.numel(), 1), dtype=x.dtype, device=x.device))
        pred = pred / pred_count.clamp_min(1.0)
        succ = succ / succ_count.clamp_min(1.0)
        h_pre = F.relu(self.pre(pred))
        h_suc = F.relu(self.suc(succ))
        return torch.cat([h_pre, h_suc], dim=1)


class DirectionalGraphSage(nn.Module):
    def __init__(self, in_dim: int, hidden: int = 48, layers: int = 3) -> None:
        super().__init__()
        dims = [in_dim] + [2 * hidden] * layers
        self.layers = nn.ModuleList(DirectionalSageLayer(dims[i], hidden) for i in range(layers))
        self.out_dim = 2 * hidden
        self.bn = nn.BatchNorm1d(self.out_dim)

    def forward_one(self, graph: Dict, device: torch.device) -> torch.Tensor:
        x = graph.get("x_tensor")
        edge_index = graph.get("edge_index_tensor")
        if x is None:
            x = torch.tensor(graph["x"], dtype=torch.float32, device=device)
        if edge_index is None:
            if graph["edges"]:
                edge_index = torch.tensor(graph["edges"], dtype=torch.long, device=device).t().contiguous()
            else:
                edge_index = torch.empty((2, 0), dtype=torch.long, device=device)
        for layer in self.layers:
            x = layer(x, edge_index)
        if x.size(0) > 1:
            x = self.bn(x)
        return x.mean(dim=0)


class RevealNet(nn.Module):
    def __init__(self, node_dim: int, graph_dim: int, ppa_classes: int, non_tree_classes: int, tree_classes: int, hidden: int = 48) -> None:
        super().__init__()
        self.encoder = DirectionalGraphSage(node_dim, hidden=hidden)
        emb_dim = self.encoder.out_dim
        self.ppa_head = nn.Linear(emb_dim + graph_dim, ppa_classes)
        self.ppa_attr_head = nn.Sequential(
            nn.LayerNorm(graph_dim),
            nn.Linear(graph_dim, 64),
            nn.ReLU(),
            nn.Linear(64, ppa_classes),
        )
        self.topology_head = nn.Linear(emb_dim + graph_dim + 1, 2)
        self.non_tree_head = nn.Linear(emb_dim + graph_dim, non_tree_classes)
        self.tree_head = nn.Linear(emb_dim + graph_dim, tree_classes)

    def _encode(self, graph: Dict, device: torch.device) -> torch.Tensor:
        emb = self.encoder.forward_one(graph, device)
        attr = graph.get("graph_attr_tensor")
        if attr is None:
            attr = torch.tensor(graph["graph_attr"], dtype=torch.float32, device=device)
        return torch.cat([emb, attr], dim=0)

    def forward_sample(self, sample: Dict, device: torch.device) -> Dict[str, torch.Tensor]:
        ppa_emb = self.encoder.forward_one(sample["ppa_graph"], device)
        ppa_attr = sample["ppa_graph"].get("graph_attr_tensor")
        if ppa_attr is None:
            ppa_attr = torch.tensor(sample["ppa_graph"]["graph_attr"], dtype=torch.float32, device=device)
        ppa_repr = torch.cat([ppa_emb, ppa_attr], dim=0)
        fsa_repr = self._encode(sample["fsa_graph"], device)
        level = torch.tensor([sample["fsa_graph"].get("max_level", 0) / 64.0], dtype=torch.float32, device=device)
        return {
            "ppa": self.ppa_head(ppa_repr),
            "ppa_attr": self.ppa_attr_head(ppa_attr),
            "topology": self.topology_head(torch.cat([fsa_repr, level], dim=0)),
            "non_tree": self.non_tree_head(fsa_repr),
            "tree": self.tree_head(fsa_repr),
        }
