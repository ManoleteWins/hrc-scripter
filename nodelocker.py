"""
End-to-end node locker.

1. Parse export -> find targets matching configurable criteria
2. For each target: navigate via TreeViewWrapper, apply freq-lock
3. After all locks: optionally run Nash solve

Supports preflop (R/3B/4B/5B) and postflop (CB) scenarios.

Usage examples:
    py nodelocker.py --seat UTG --facing 3B --action fold --deviation 5
    py nodelocker.py --seat BU  --facing R  --action raise --deviation 5
    py nodelocker.py --seat UTG --facing CB --action fold --deviation 5
    py nodelocker.py --seat UTG --facing CB --dry-run
"""
from __future__ import annotations

import argparse
import re
import time

from hrc_driver import HRC
from export_parser import ExportTree, ExportNode, NavStep, Target
from postflop_nav import SCENARIOS, walk_postflop, _ocr_seat


# --------------- Action mapping ---------------

ACTION_NAMES = {
    "fold": "folds",
    "call": "calls",
    "raise": "raises",
    "check": "checks",
    "bet": "bets",
}

FACING_TO_PRIOR_RAISES = {
    "3B": 1,     # 3-bet spot: facing 1 prior raise (an open)
    "V3B": 2,    # vs 3-bet: facing 2 prior raises (open + 3-bet)
    "4B": 2,     # 4-bet spot: facing 2 prior raises (you opened, got 3-bet)
    "V4B": 3,    # vs 4-bet: facing 3 prior raises
    "5B": 3,     # 5-bet spot: facing 3 prior raises (you 3-bet, got 4-bet)
    "V5B": 4,    # vs 5-bet: facing 4 prior raises
}

DIALOG_ROW = {
    "fold": 0,
    "call": 1,
    "raise": 2,
    "check": 0,
    "bet": 1,
}


def _action_dialog_row(action_name: str) -> int:
    return DIALOG_ROW.get(action_name, 0)


ALL_ACTION_LETTERS = ("F", "C", "R", "3B", "4B", "5B", "X", "B")

def _mark_node_touched(touched_nodes: set, nav_steps: list[NavStep], seat: str):
    """Mark all action variants at a node as touched (freq-locked).
    Prevents range-lock from overwriting on the same HRC node."""
    base = tuple((s.seat, s.letter) for s in nav_steps)
    touched_nodes.add(base)
    for letter in ALL_ACTION_LETTERS:
        touched_nodes.add(base + ((seat, letter),))


# --------------- UIA helpers ---------------

def _item_letter(it) -> str:
    return (it.window_text() or "").strip()


def _item_seat(hrc: HRC, it) -> str | None:
    it.select()
    time.sleep(0.35)
    rng = hrc.read_range()
    return rng.position if rng else None


def _item_seat_ocr(it) -> str | None:
    """Get seat from OCR (for postflop where Range pane shows NaN)."""
    ocr = HRC.ocr_freq_from_tree_item(it, raw_text=True)
    if ocr:
        m = re.search(r"(UTG|HJ|CO|BU|SB|BB)", ocr)
        return m.group(1) if m else None
    return None


def _get_tv(hrc: HRC):
    return list(hrc._dlg.descendants(control_type="Tree"))[0]


# --------------- Range locking ---------------

def _collect_lock_points(targets: list[Target]) -> list[list[NavStep]]:
    seen = set()
    lock_points = []
    for t in targets:
        for i, step in enumerate(t.nav_steps):
            if step.seat == t.seat:
                key = tuple((s.seat, s.letter) for s in t.nav_steps[:i + 1])
                if key not in seen:
                    seen.add(key)
                    lock_points.append(list(t.nav_steps[:i + 1]))
    lock_points.sort(key=len)
    return lock_points


def lock_intermediate_ranges(hrc: HRC, tv, targets: list[Target],
                             touched_nodes: set | None = None) -> int:
    """Lock range at intermediate nodes, skipping any already touched
    (either range-locked or freq-locked)."""
    if touched_nodes is None:
        touched_nodes = set()
    lock_points = _collect_lock_points(targets)
    lock_points = [lp for lp in lock_points
                   if tuple((s.seat, s.letter) for s in lp) not in touched_nodes]
    print(f"Locking {len(lock_points)} intermediate range(s)...")

    locked = 0
    for lp in lock_points:
        for r in tv.roots():
            try:
                r.collapse()
            except Exception:
                pass
        time.sleep(0.3)

        current_items = tv.roots()
        ok = True
        for si, step in enumerate(lp):
            found = None
            for item in current_items:
                if _item_letter(item) != step.letter:
                    continue
                seat = _item_seat(hrc, item)
                if seat == step.seat:
                    found = item
                    break
            if found is None:
                print(f"  LOCK NAV FAIL: {step.seat}-{step.letter}")
                ok = False
                break

            if si == len(lp) - 1:
                hrc.toggle_range_lock(tree_item=found)
                key = tuple((s.seat, s.letter) for s in lp)
                touched_nodes.add(key)
                steps_str = " > ".join(f"{s.seat}-{s.letter}" for s in lp)
                print(f"  Locked range at [{steps_str}]")
                locked += 1
            else:
                found.expand()
                time.sleep(0.5)
                current_items = found.children()

    return locked


# --------------- Navigation (preflop) ---------------

def navigate_to_target(hrc: HRC, tv, target: Target) -> bool:
    for r in tv.roots():
        try:
            r.collapse()
        except Exception:
            pass
    time.sleep(0.3)

    current_items = tv.roots()

    for si, step in enumerate(target.nav_steps):
        found = None
        for item in current_items:
            if _item_letter(item) != step.letter:
                continue
            seat = _item_seat(hrc, item)
            if seat == step.seat:
                found = item
                break
        if found is None:
            print(f"  NAV FAIL step {si}: {step.seat}-{step.letter}")
            return False
        found.expand()
        time.sleep(0.5)
        current_items = found.children()

    for item in current_items:
        seat = _item_seat(hrc, item)
        if seat == target.seat:
            return True

    print(f"  NAV FAIL: {target.seat} not found among children")
    return False


# --------------- Postflop c-bet navigation ---------------

def _find_cbet_targets_from_export(tree: ExportTree, seat: str,
                                   exclude_multiway: bool = True,
                                   max_raisers: int = 2) -> list[Target]:
    """Find preflop nodes where `seat` calls and the hand goes to flop (non-all-in).

    Handles both direct calls (UTG calls, preflop ends) and calls followed
    by other players folding (e.g. squeeze spots where UTG calls then BU folds).
    """
    seat_player = None
    for p, s in tree.pos_map.items():
        if s == seat:
            seat_player = p
            break
    if seat_player is None:
        return []

    stack = max(tree.settings["handdata"]["stacks"])
    results = []
    seen_nids = set()

    def _reaches_flop_after_call(node, call_action):
        """Check if this call leads to flop (possibly via other players folding).
        Returns True if all remaining actions after the call are folds to terminal."""
        child_nid = call_action.get("node")
        if child_nid is None:
            return True
        # Follow fold-only paths: if the child node's only non-terminal
        # action is fold, and that fold leads to another fold-only node, etc.
        visited = set()
        cur = child_nid
        while cur is not None and cur not in visited:
            visited.add(cur)
            child_node = tree.nodes.get(cur)
            if child_node is None:
                return False
            if child_node.street != 0:
                return False
            # Check if this node only has fold (leading onward) or terminal actions
            fold_action = None
            has_non_fold = False
            for a in child_node.actions:
                if a["type"] == "F":
                    fold_action = a
                else:
                    has_non_fold = True
            if not has_non_fold and fold_action:
                # Only fold available — follow it
                cur = fold_action.get("node")
                if cur is None:
                    return True
            elif fold_action and fold_action.get("node") is None:
                # Fold leads to terminal (hand goes to flop via this path)
                return True
            else:
                return False
        return False

    def _predicate(t: ExportTree, node: ExportNode) -> bool:
        if node.street != 0:
            return False
        if node.player != seat_player:
            return False
        # Skip all-in: last raise == stack
        last_raise_amt = 0
        for s in node.sequence:
            if s["type"] == "R" and s["street"] == 0:
                last_raise_amt = s.get("amount", 0)
        if last_raise_amt >= stack:
            return False
        # Check if any call action reaches flop
        has_call_to_flop = False
        for a in node.actions:
            if a["type"] == "C":
                if _reaches_flop_after_call(node, a):
                    has_call_to_flop = True
                    break
        if not has_call_to_flop:
            return False

        seq = node.sequence + [{"player": node.player, "type": "C", "street": 0}]

        # Exclude multiway: count players still in at flop (last action != F)
        if exclude_multiway:
            last_action = {}
            for s in seq:
                last_action[s["player"]] = s["type"]
            players_in = sum(1 for a in last_action.values() if a != "F")
            if players_in > 2:
                return False

        # Exclude pots where 3+ different players raised
        raisers = set(s["player"] for s in seq if s["type"] == "R")
        if len(raisers) > max_raisers:
            return False

        return True

    targets = tree.find_targets(_predicate)
    # Append the call itself as a nav step (it's a preflop action, not in export DFS)
    for t in targets:
        t.nav_steps.append(NavStep(seat=seat, letter="C", action_type="C"))
    return targets


def navigate_postflop(hrc: HRC, tv, target: Target, target_seat: str,
                      scenario_name: str, target_action: str,
                      on_target=None) -> list:
    """Navigate preflop to target, expand into flop, walk postflop template.

    Returns list of (tree_item, ocr_freq, letter) tuples."""
    scenario = SCENARIOS[scenario_name]

    # Navigate preflop
    for r in tv.roots():
        try:
            r.collapse()
        except Exception:
            pass
    time.sleep(0.3)

    current_items = tv.roots()
    for si, step in enumerate(target.nav_steps):
        found = None
        for item in current_items:
            if _item_letter(item) != step.letter:
                continue
            seat = _item_seat(hrc, item)
            if seat == step.seat:
                found = item
                break
        if found is None:
            print(f"  NAV FAIL step {si}: {step.seat}-{step.letter}")
            return []
        found.expand()
        time.sleep(0.5)
        current_items = found.children()

    # current_items is now the flop children (last nav_step was the call)
    flop_items = current_items
    if not flop_items:
        print("  No flop children")
        return []

    # Determine aggressor seat (last preflop raiser)
    aggressor_seat = None
    for s in reversed(target.nav_steps):
        if s.letter in ("R", "3B", "4B", "5B"):
            aggressor_seat = s.seat
            break
    if not aggressor_seat:
        aggressor_seat = target.nav_steps[0].seat if target.nav_steps else None
    if not aggressor_seat:
        print("  Cannot determine aggressor seat")
        return []

    # Map action name to tree letter for target filtering
    action_to_letter = {
        "fold": "F", "call": "C", "raise": "R",
        "check": "X", "bet": "B",
    }
    target_letter = action_to_letter.get(target_action, "F")

    return walk_postflop(scenario, flop_items, aggressor_seat, target_seat, target_letter,
                         on_target=on_target)


# --------------- Freq-lock application ---------------

def apply_lock(hrc: HRC, tv, row: int, target_pct: float) -> bool:
    ok = hrc.open_freq_lock_dialog(timeout=4.0)
    if not ok:
        print("  LOCK FAIL: could not open freq-lock dialog")
        return False
    hrc.apply_freq_lock({row: target_pct})
    time.sleep(0.5)
    from pywinauto.keyboard import send_keys
    tv.click_input()
    time.sleep(0.3)
    send_keys("{LEFT}")
    time.sleep(0.3)
    send_keys("{RIGHT}")
    time.sleep(0.5)
    return True


# --------------- Predicates ---------------

def make_predicate(seat: str, facing: str):
    """Build a predicate for preflop scenarios.

    Spots where YOU act (3B/4B/5B): you haven't raised yet at this level.
      3B: 1 prior raise, you're NOT the raiser.
      4B: 2 prior raises, you WERE the opener (1st raise).
      5B: 3 prior raises, you WERE the 3-bettor (2nd raise).

    Spots where you FACE an action (V3B/V4B/V5B): you raised previously.
      V3B: 2 prior raises, you WERE the opener (1st raise).
      V4B: 3 prior raises, you WERE the 3-bettor (2nd raise).
      V5B: 4 prior raises, you WERE the 4-bettor (3rd raise).
    """
    prior_raises_needed = FACING_TO_PRIOR_RAISES.get(facing)

    # Which raise level the player must have been (0 = hasn't raised yet)
    PLAYER_RAISE_LEVEL = {
        "3B": 0,    # hasn't raised, facing an open
        "V3B": 1,   # was the opener
        "4B": 1,    # was the opener, facing 3-bet
        "V4B": 2,   # was the 3-bettor
        "5B": 2,    # was the 3-bettor, facing 4-bet
        "V5B": 3,   # was the 4-bettor
    }
    player_raise_level = PLAYER_RAISE_LEVEL.get(facing)

    def predicate(tree: ExportTree, node: ExportNode) -> bool:
        if node.street != 0:
            return False
        if tree.seat(node) != seat:
            return False
        if prior_raises_needed is None:
            return False
        seq = node.sequence
        prior_raises = sum(1 for s in seq if s["type"] == "R" and s["street"] == 0)
        if prior_raises != prior_raises_needed:
            return False
        if player_raise_level == 0:
            return True
        raise_count = 0
        for s in seq:
            if s["type"] == "R" and s["street"] == 0:
                raise_count += 1
                if raise_count == player_raise_level:
                    return tree.pos_map.get(s["player"]) == seat
        return False

    return predicate


# --------------- Main ---------------

ALL_SEATS = ["UTG", "HJ", "CO", "BU", "SB", "BB"]
ALL_FACING = list(FACING_TO_PRIOR_RAISES.keys()) + list(SCENARIOS.keys())
ALL_ACTIONS = list(ACTION_NAMES.keys())


def run_preflop(args, tree, hrc, tv, touched_nodes: set = None):
    predicate = make_predicate(args.seat, args.facing)
    targets = tree.find_targets(predicate)
    print(f"Found {len(targets)} {args.seat} facing {args.facing} nodes")

    if not targets:
        return

    if touched_nodes is None:
        touched_nodes = set()

    if not args.dry_run:
        lock_intermediate_ranges(hrc, tv, targets, touched_nodes)

    succeeded = 0
    failed = 0
    for ti, t in enumerate(targets):
        steps_str = " > ".join(f"{s.seat}-{s.letter}" for s in t.nav_steps)
        node_key = tuple((s.seat, s.letter) for s in t.nav_steps)
        print(f"\n[{ti+1}/{len(targets)}] node={t.nid}  nav=[{steps_str}]")

        if node_key in touched_nodes:
            print("  SKIP: already locked")
            continue

        ok = navigate_to_target(hrc, tv, t)
        if not ok:
            failed += 1
            continue

        rng = hrc.read_range()
        if not rng or not rng.actions:
            print("  FAIL: no range data")
            failed += 1
            continue

        abs_freqs = [(a.action, a.freq) for a in rng.actions]
        total = sum(f for _, f in abs_freqs)
        if total == 0:
            print("  FAIL: zero total freq")
            failed += 1
            continue

        dialog_row = _action_dialog_row(args.action)
        target_action_name = ACTION_NAMES.get(args.action, args.action)
        rng_idx = next((i for i, a in enumerate(rng.actions) if a.action == target_action_name), None)
        if rng_idx is None:
            current_rel = 0.0
        else:
            current_rel = abs_freqs[rng_idx][1] / total * 100
        new_pct = min(100.0, max(0.0, current_rel + args.deviation))
        print(f"  {args.action}: {current_rel:.1f}% -> {new_pct:.1f}%")

        if args.dry_run:
            print(f"  DRY RUN: would lock {args.action} to {new_pct:.1f}%")
            succeeded += 1
        else:
            if apply_lock(hrc, tv, dialog_row, new_pct):
                print(f"  LOCKED {args.action}={new_pct:.1f}%")
                _mark_node_touched(touched_nodes, t.nav_steps, args.seat)
                succeeded += 1
            else:
                failed += 1

    print(f"\n{'='*50}")
    print(f"Freq-locks: {succeeded} applied, {failed} failed, {len(targets)} total")
    return succeeded


def run_postflop(args, tree, hrc, tv, touched_nodes: set = None):
    """Handle postflop scenarios: find preflop lines where seat called,
    navigate to flop, walk postflop template, OCR freq, apply lock."""
    entries = _find_cbet_targets_from_export(tree, args.seat)
    scenario = SCENARIOS[args.facing]
    print(f"Found {len(entries)} preflop lines where {args.seat} calls to flop")
    print(f"Scenario: {scenario.description}")

    if not entries:
        return 0

    if touched_nodes is None:
        touched_nodes = set()

    if not args.dry_run:
        lock_intermediate_ranges(hrc, tv, entries, touched_nodes)

    succeeded = 0
    failed = 0
    total_spots = 0

    for ti, t in enumerate(entries):
        steps_str = " > ".join(f"{s.seat}-{s.letter}" for s in t.nav_steps)
        print(f"\n[{ti+1}/{len(entries)}] preflop line node={t.nid}  nav=[{steps_str}]")

        lock_results = {"succeeded": 0, "failed": 0, "spots": 0}

        def _on_target(item, freq, resp_letter):
            lock_results["spots"] += 1
            if freq is None:
                print(f"  {args.seat}-{resp_letter}: freq=OCR_FAIL")
                lock_results["failed"] += 1
                return

            dialog_row = _action_dialog_row(args.action)
            new_pct = min(100.0, max(0.0, freq + args.deviation))
            print(f"  {args.seat}-{resp_letter}: {args.action} {freq:.1f}% -> {new_pct:.1f}%")

            if args.dry_run:
                print(f"  DRY RUN: would lock {args.action} to {new_pct:.1f}%")
                lock_results["succeeded"] += 1
            else:
                if apply_lock(hrc, tv, dialog_row, new_pct):
                    print(f"  LOCKED {args.action}={new_pct:.1f}%")
                    _mark_node_touched(touched_nodes, t.nav_steps, args.seat)
                    lock_results["succeeded"] += 1
                else:
                    lock_results["failed"] += 1

        navigate_postflop(hrc, tv, t, args.seat, args.facing, args.action,
                          on_target=_on_target)

        if lock_results["spots"] == 0:
            print("  No matching postflop spots found")
            failed += 1
        else:
            succeeded += lock_results["succeeded"]
            failed += lock_results["failed"]
            total_spots += lock_results["spots"]

    print(f"\n{'='*50}")
    print(f"Freq-locks: {succeeded} applied, {failed} failed, {total_spots} spots across {len(entries)} lines")
    return succeeded


def main():
    parser = argparse.ArgumentParser(
        description="HRC node locker — apply freq-lock deviations across matching nodes",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""examples:
  py nodelocker.py --seat UTG --facing 3B --action fold --deviation 5
  py nodelocker.py --seat BU  --facing R  --action raise --deviation 5
  py nodelocker.py --seat UTG --facing CB --action fold --deviation 5
  py nodelocker.py --seat BB  --facing CB --action fold --deviation 3 --dry-run""",
    )
    parser.add_argument("export", nargs="?",
                        default="C:/Users/sergi/HoldemResources/SavedHands/6max.zip")
    parser.add_argument("--seat", required=True, choices=ALL_SEATS,
                        help="Leaky player's seat")
    parser.add_argument("--facing", required=True, choices=ALL_FACING,
                        help="What the player is facing (R/3B/4B/5B=preflop, CB=flop c-bet)")
    parser.add_argument("--action", default="fold", choices=ALL_ACTIONS,
                        help="Which action to deviate (default: fold)")
    parser.add_argument("--deviation", type=float, default=5.0,
                        help="Deviation in percentage points (default: +5)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Navigate and show what would be locked, but don't apply")
    parser.add_argument("--solve", action="store_true",
                        help="Run Nash solve after all locks")
    parser.add_argument("--ci-target", type=float, default=10.0,
                        help="CI Target for Nash solve convergence (default: 10.0)")
    args = parser.parse_args()

    tree = ExportTree(args.export)
    hrc = HRC.connect()
    tv = _get_tv(hrc)

    if args.facing in SCENARIOS:
        succeeded = run_postflop(args, tree, hrc, tv)
    else:
        succeeded = run_preflop(args, tree, hrc, tv)

    if args.solve and not args.dry_run and succeeded and succeeded > 0:
        print("\nRunning Nash solve...")
        ci = getattr(args, "ci_target", None)
        ok = hrc.run_nash_and_wait(timeout=600, ci_target=ci)
        print("Solve complete" if ok else "Solve timed out")


if __name__ == "__main__":
    main()
