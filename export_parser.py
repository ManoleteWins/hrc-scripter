"""
Parse an HRC export zip. Build the tree, find nodes matching a predicate,
and compute UIA navigation paths (action indices with F filtered out).
"""
from __future__ import annotations
import json
import os
import zipfile
from dataclasses import dataclass, field
from typing import Callable, Optional


POSITIONS_6MAX = {0: "UTG", 1: "HJ", 2: "CO", 3: "BU", 4: "SB", 5: "BB"}
POSITIONS_3MAX = {0: "BU", 1: "SB", 2: "BB"}


def position_map(n_players: int) -> dict[int, str]:
    if n_players == 6:
        return POSITIONS_6MAX
    if n_players == 3:
        return POSITIONS_3MAX
    return {i: f"P{i}" for i in range(n_players)}


@dataclass
class ExportNode:
    nid: int
    player: int
    street: int
    actions: list[dict]
    sequence: list[dict]
    hands: dict
    children_ids: list[int] = field(default_factory=list)


@dataclass
class NavStep:
    seat: str      # e.g. "HJ"
    letter: str    # e.g. "3B" — the HRC Outline label
    action_type: str  # raw export type: F/R/C

@dataclass
class Target:
    nid: int
    seat: str
    fold_pct: float
    nav_steps: list[NavStep]  # non-fold steps from root to this node's parent action
    sequence_desc: str


class ExportTree:
    def __init__(self, zip_path: str):
        self.nodes: dict[int, ExportNode] = {}
        self.settings: dict = {}
        self.pos_map: dict[int, str] = {}
        self._load(zip_path)

    def _load(self, zip_path: str):
        with zipfile.ZipFile(zip_path) as z:
            self.settings = json.loads(z.read("settings.json"))
            for n in z.namelist():
                if n.startswith("nodes/") and n.endswith(".json"):
                    nid = int(os.path.basename(n).split(".")[0])
                    raw = json.loads(z.read(n))
                    self.nodes[nid] = ExportNode(
                        nid=nid,
                        player=raw["player"],
                        street=raw["street"],
                        actions=raw["actions"],
                        sequence=raw.get("sequence", []),
                        hands=raw.get("hands", {}),
                        children_ids=[a["node"] for a in raw["actions"] if "node" in a],
                    )
        n_players = len(self.settings["handdata"]["stacks"])
        self.pos_map = position_map(n_players)
        self.bb = self.settings["handdata"]["blinds"][0]

    def seat(self, node: ExportNode) -> str:
        return self.pos_map.get(node.player, f"P{node.player}")

    def fold_pct(self, node: ExportNode) -> float:
        total_w = 0.0
        fold_w = 0.0
        fold_idx = None
        for i, a in enumerate(node.actions):
            if a["type"] == "F":
                fold_idx = i
                break
        if fold_idx is None:
            return 0.0
        for combo, d in node.hands.items():
            w = d["weight"]
            total_w += w
            fold_w += w * d["played"][fold_idx]
        return (fold_w / total_w * 100.0) if total_w > 0 else 0.0

    def action_label(self, action: dict, seq: list[dict]) -> str:
        """Approximate the HRC Outline label for an action."""
        t = action["type"]
        if t == "F":
            return "F"
        if t == "C":
            return "C"
        if t == "R":
            prior_raises = sum(1 for s in seq if s["type"] == "R" and s["street"] == 0)
            if prior_raises == 0:
                return "R"
            elif prior_raises == 1:
                return "3B"
            elif prior_raises == 2:
                return "4B"
            else:
                return f"{prior_raises + 2}B"
        return t

    def find_targets(
        self,
        predicate: Callable[["ExportTree", ExportNode], bool],
        root_nid: int = 0,
    ) -> list[Target]:
        """DFS the tree, return all nodes matching the predicate with nav steps."""
        targets = []
        self._dfs(root_nid, [], predicate, targets)
        return targets

    def _dfs(
        self,
        nid: int,
        nav_steps: list[NavStep],
        predicate: Callable[["ExportTree", ExportNode], bool],
        targets: list[Target],
    ):
        node = self.nodes.get(nid)
        if node is None:
            return
        if predicate(self, node):
            seq_parts = []
            for s in node.sequence:
                pos = self.pos_map.get(s["player"], f"P{s['player']}")
                amt_bb = round(s["amount"] / self.bb, 2) if s.get("amount") else ""
                seq_parts.append(f"{pos}-{s['type']}{amt_bb}")
            targets.append(Target(
                nid=nid,
                seat=self.seat(node),
                fold_pct=self.fold_pct(node),
                nav_steps=list(nav_steps),
                sequence_desc=" > ".join(seq_parts) if seq_parts else "(root)",
            ))
        for i, action in enumerate(node.actions):
            child_nid = action.get("node")
            if child_nid is None:
                continue
            if action["type"] == "F":
                self._dfs(child_nid, nav_steps, predicate, targets)
            else:
                child_node = self.nodes.get(child_nid)
                seq_so_far = node.sequence + [{
                    "player": node.player, "type": action["type"],
                    "amount": action.get("amount", 0), "street": node.street,
                }]
                label = self.action_label(action, node.sequence)
                step = NavStep(
                    seat=self.seat(node),
                    letter=label,
                    action_type=action["type"],
                )
                self._dfs(child_nid, nav_steps + [step], predicate, targets)


def utg_faces_3b(tree: ExportTree, node: ExportNode) -> bool:
    if node.street != 0:
        return False
    if tree.seat(node) != "UTG":
        return False
    prior_raises = sum(
        1 for s in node.sequence if s["type"] == "R" and s["street"] == 0
    )
    return prior_raises == 2  # UTG opened (1) + someone 3-bet/squeezed (2)


if __name__ == "__main__":
    import sys
    zip_path = sys.argv[1] if len(sys.argv) > 1 else "C:/Users/sergi/HoldemResources/SavedHands/6max.zip"
    tree = ExportTree(zip_path)
    print(f"Loaded {len(tree.nodes)} nodes, {len(tree.pos_map)} players")
    print(f"BB={tree.bb}\n")

    targets = tree.find_targets(utg_faces_3b)
    print(f"Found {len(targets)} UTG-facing-3B nodes:\n")
    for t in targets:
        steps = " > ".join(f"{s.seat}-{s.letter}" for s in t.nav_steps)
        print(f"  node={t.nid:<5} fold={t.fold_pct:5.1f}%  nav=[{steps}]  seq={t.sequence_desc}")
