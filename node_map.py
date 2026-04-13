"""
Discovery-based node mapping. For each TreeItem in the HRC window, call .select()
and read the resulting Range. Match against export nodes by STRUCTURE:
  (position, action types and amounts) — stable regardless of solver state.
"""
from __future__ import annotations

import time
from typing import Optional

from hrc_driver import HRC


# Player index → position (3-handed; extend for 6-max)
POSITION_BY_PLAYER_3 = {0: "BU", 1: "SB", 2: "BB"}
POSITION_BY_PLAYER_6 = {0: "UTG", 1: "HJ", 2: "CO", 3: "BU", 4: "SB", 5: "BB"}


def position_map(n_players: int) -> dict[int, str]:
    if n_players == 3:
        return POSITION_BY_PLAYER_3
    if n_players == 6:
        return POSITION_BY_PLAYER_6
    return {i: f"P{i}" for i in range(n_players)}


def node_structure(node, pos_map, big_blind: int):
    pos = pos_map.get(node["player"], f"P{node['player']}")
    # Normalize action signature: list of (type, amount_in_bb_or_None)
    sig = []
    for a in node["actions"]:
        t = a["type"]
        amt = a.get("amount")
        if t == "R":
            bb_amt = round(amt / big_blind, 2) if amt is not None else None
            sig.append(("R", bb_amt))
        elif t == "C":
            bb_amt = round(amt / big_blind, 2) if amt is not None else None
            sig.append(("C", bb_amt))
        else:
            sig.append((t, None))
    return (pos, tuple(sig))


def range_structure(rng):
    """Turn a RangeRead into the same (pos, tuple-of-(type, bb)) structure."""
    if not rng:
        return None
    sig = []
    type_map = {"folds": "F", "fold": "F", "checks": "X", "check": "X",
                "calls": "C", "call": "C", "raises": "R", "raise": "R",
                "bets": "B", "bet": "B", "all-in": "R", "shoves": "R"}
    for a in rng.actions:
        t = type_map.get(a.action.lower(), "?")
        bb = None
        if a.size:
            # Strip unit
            s = a.size.lower().replace("bb", "").strip()
            try:
                bb = round(float(s), 2)
            except ValueError:
                bb = None
        sig.append((t, bb))
    return (rng.position, tuple(sig))


def discover_mapping(hrc: HRC, export_nodes: dict[int, dict], settings: dict) -> dict[int, object]:
    bb = settings["handdata"]["blinds"][0]  # BB = first entry? Actually it's [BB, SB, ...]? check
    # Based on earlier analysis, blinds[0]=BB for this hand
    n_players = len(settings["handdata"]["stacks"])
    pos_map = position_map(n_players)

    # Pre-compute export structures
    export_sigs = {}
    for nid, node in export_nodes.items():
        if node.get("street") != 0:
            continue
        export_sigs[nid] = node_structure(node, pos_map, bb)

    items = list(hrc._dlg.descendants(control_type="TreeItem"))
    print(f"Found {len(items)} TreeItems. Probing each...\n")

    mapping = {}
    for i, it in enumerate(items):
        try:
            text = (it.window_text() or "").strip()
            it.select()
        except Exception as e:
            continue
        time.sleep(0.25)
        rng = hrc.read_range()
        sig = range_structure(rng)
        if not sig:
            continue

        matches = [nid for nid, s in export_sigs.items() if s == sig]
        if len(matches) == 1:
            nid = matches[0]
            if nid not in mapping:
                mapping[nid] = it
                print(f"[{i:>2}] {text!r:<6} → node {nid}  sig={sig}")
        elif len(matches) > 1:
            # Multiple export nodes share this signature (e.g. same position + sizes). Just record it.
            if matches[0] not in mapping:
                mapping[matches[0]] = it
                print(f"[{i:>2}] {text!r:<6} → node {matches[0]} (AMBIGUOUS, {len(matches)} match)  sig={sig}")
        else:
            # Sig doesn't correspond to any export node — may be postflop or oddity
            pass

    return mapping


if __name__ == "__main__":
    import sys, io, json, zipfile, os
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

    export_path = "C:/Users/sergi/HoldemResources/SavedHands/Hand_locked_test.zip"
    export_nodes = {}
    with zipfile.ZipFile(export_path) as z:
        settings = json.loads(z.read("settings.json"))
        for n in z.namelist():
            if n.startswith("nodes/") and n.endswith(".json"):
                idx = int(os.path.basename(n).split(".")[0])
                export_nodes[idx] = json.loads(z.read(n))

    hrc = HRC.connect()
    mapping = discover_mapping(hrc, export_nodes, settings)
    print(f"\nMapped {len(mapping)}/{len([n for n in export_nodes.values() if n.get('street')==0])} preflop nodes")

    # Show facing-3b nodes mapped
    print("\nFacing-3b nodes (prior_raises>=2):")
    for nid, node in sorted(export_nodes.items()):
        seq = node.get("sequence", [])
        prior_raises = sum(1 for a in seq if a.get("type") == "R" and a.get("street") == 0)
        if prior_raises >= 2:
            mark = "✓" if nid in mapping else "✗"
            pos = POSITION_BY_PLAYER_3.get(node["player"], f"P{node['player']}")
            print(f"  {mark} node {nid}: {pos} facing {prior_raises}-bet")
