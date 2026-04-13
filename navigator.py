"""
Targeted path navigator. Given a target sequence from an export node,
walk from root expanding only the needed children at each level.

A sequence is a list of {"player": int, "type": "F"|"C"|"R"|"X", "amount": int, "street": int}.

HRC labels in the Outline:
  F → 'F'  (fold)
  C → 'C'  (call)
  X → 'X'  (check)
  R preflop → 'R' for 1st raise, '3B' for 2nd, '4B' for 3rd, '5B' for 4th
  R postflop → 'R' (any raise after a B)
  B → 'B'  (first bet on a postflop street)
"""
from __future__ import annotations
import time
from typing import Optional

from hrc_driver import HRC


def action_label_for(seq_so_far: list[dict], action: dict) -> str:
    t = action["type"]
    street = action.get("street", 0)
    if t in ("F", "C", "X", "B"):
        return t
    if t == "R":
        if street == 0:
            # Count raises on preflop before this one
            n_prior_raises = sum(1 for a in seq_so_far if a["type"] == "R" and a.get("street", 0) == 0)
            # 1st raise on preflop = 'R'; subsequent = '3B'/'4B'/'5B'
            return ["R", "3B", "4B", "5B", "6B"][min(n_prior_raises, 4)]
        else:
            return "R"
    return "?"


def get_treeitem_children(item) -> list:
    """Return direct child TreeItems of an item."""
    out = []
    try:
        for c in item.children():
            try:
                if c.element_info.control_type == "TreeItem":
                    out.append(c)
            except Exception:
                pass
    except Exception:
        pass
    return out


def find_outline_root(hrc: HRC):
    """Find the root TreeItem of the Outline (game tree)."""
    all_items = list(hrc._dlg.descendants(control_type="TreeItem"))
    # Heuristic: the root has no TreeItem ancestor and its .select() changes Range.
    # Try each "rootless" candidate.
    candidates = []
    for it in all_items:
        try:
            parent = it.parent()
            depth = 0
            is_root = True
            while parent and depth < 15:
                try:
                    if parent.element_info.control_type == "TreeItem":
                        is_root = False
                        break
                except Exception:
                    break
                parent = parent.parent()
                depth += 1
            if is_root:
                candidates.append(it)
        except Exception:
            continue
    print(f"Found {len(candidates)} rootless TreeItem candidates")
    return candidates


def navigate_to(hrc: HRC, sequence: list[dict]) -> Optional[object]:
    """Walk sequence from Outline root, return the final selected TreeItem or None."""
    roots = find_outline_root(hrc)
    if not roots:
        print("No Outline roots found")
        return None

    # Try each root until we can match the first action
    for root in roots:
        # Expand root
        try:
            state = root.element_info.element.CurrentExpandCollapseState
            if state == 0:
                root.expand()
                time.sleep(0.3)
        except Exception:
            pass

        children = get_treeitem_children(root)
        if not children:
            continue

        # Try to walk the sequence starting here
        current_parent = root
        seq_so_far = []
        matched_full = True
        last_selected = None
        for step in sequence:
            label = action_label_for(seq_so_far, step)
            # Among current_parent's children, find one matching label
            try:
                state = current_parent.element_info.element.CurrentExpandCollapseState
                if state == 0:
                    current_parent.expand()
                    time.sleep(0.3)
            except Exception:
                pass
            kids = get_treeitem_children(current_parent)
            matches = [k for k in kids if (k.window_text() or "").strip() == label]
            if not matches:
                # Wrong root or missing path
                matched_full = False
                break
            # If multiple matches, we'd need amount disambiguation — try first for now
            if len(matches) > 1 and step.get("amount") is not None:
                print(f"  WARN: {len(matches)} '{label}' siblings; picking first")
            chosen = matches[0]
            try:
                chosen.select()
            except Exception:
                pass
            time.sleep(0.2)
            seq_so_far.append(step)
            current_parent = chosen
            last_selected = chosen

        if matched_full:
            return last_selected

    return None


if __name__ == "__main__":
    import sys, io, json, zipfile, os
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", write_through=True)

    # Load export and pick target: first facing-3b node for player 1 (SB)
    export_path = "C:/Users/sergi/HoldemResources/SavedHands/Hand_locked_test.zip"
    nodes = {}
    with zipfile.ZipFile(export_path) as z:
        for n in z.namelist():
            if n.startswith("nodes/") and n.endswith(".json"):
                idx = int(os.path.basename(n).split(".")[0])
                nodes[idx] = json.loads(z.read(n))

    target_id = 7  # SB facing 3b after BU folds, SB raises, BB 3-bets
    target = nodes[target_id]
    print(f"Target node {target_id}: player={target['player']}, seq={target['sequence']}\n")

    hrc = HRC.connect()
    result = navigate_to(hrc, target["sequence"])
    if result:
        time.sleep(0.4)
        rng = hrc.read_range()
        print(f"\nSelected. Range now shows: {rng.raw if rng else '(none)'}")
    else:
        print("Navigation failed")
