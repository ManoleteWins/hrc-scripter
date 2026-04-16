"""
End-to-end node locker.

1. Parse export -> find targets matching configurable criteria
2. For each target: navigate via TreeViewWrapper, apply freq-lock
3. After all locks: optionally run Nash solve

Usage examples:
    py nodelocker.py --seat UTG --facing 3B --action fold --deviation 5.0
    py nodelocker.py --seat BB --facing 4B --action fold --deviation 10.0
    py nodelocker.py --seat SB --facing 3B --action call --deviation -3.0
    py nodelocker.py --seat UTG --facing 3B --dry-run
"""
from __future__ import annotations

import argparse
import time

from hrc_driver import HRC
from export_parser import ExportTree, ExportNode, NavStep, Target


# --------------- Action mapping ---------------

ACTION_NAMES = {
    "fold": "folds",
    "call": "calls",
    "raise": "raises",
    "check": "checks",
    "bet": "bets",
}

FACING_TO_PRIOR_RAISES = {
    "R": 1,    # facing an open raise
    "3B": 2,   # facing a 3-bet
    "4B": 3,   # facing a 4-bet
    "5B": 4,   # facing a 5-bet
}

# Dialog row mapping: the freq-lock dialog always shows ALL actions,
# even at 0%. Preflop order: fold=0, call=1, raise(s)=2+.
DIALOG_ROW = {
    "fold": 0,
    "call": 1,
    "raise": 2,
    "check": 0,
    "bet": 1,
}


def _action_dialog_row(action_name: str) -> int:
    """Return the freq-lock dialog row for a given action."""
    return DIALOG_ROW.get(action_name, 0)


# --------------- UIA helpers ---------------

def _item_letter(it) -> str:
    return (it.window_text() or "").strip()


def _item_seat(hrc: HRC, it) -> str | None:
    it.select()
    time.sleep(0.35)
    rng = hrc.read_range()
    return rng.position if rng else None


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


def lock_intermediate_ranges(hrc: HRC, tv, targets: list[Target]) -> int:
    lock_points = _collect_lock_points(targets)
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
                steps_str = " > ".join(f"{s.seat}-{s.letter}" for s in lp)
                print(f"  Locked range at [{steps_str}]")
                locked += 1
            else:
                found.expand()
                time.sleep(0.5)
                current_items = found.children()

    return locked


# --------------- Navigation ---------------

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


# --------------- Freq-lock application ---------------

def apply_lock(hrc: HRC, tv, row: int, target_pct: float) -> bool:
    ok = hrc.open_freq_lock_dialog(timeout=4.0)
    if not ok:
        print("  LOCK FAIL: could not open freq-lock dialog")
        return False
    hrc.apply_freq_lock({row: target_pct})
    time.sleep(0.5)
    # Recover tree after dialog closes (SWT expand bug)
    from pywinauto.keyboard import send_keys
    tv.click_input()
    time.sleep(0.3)
    send_keys("{LEFT}")
    time.sleep(0.3)
    send_keys("{RIGHT}")
    time.sleep(0.5)
    return True


# --------------- Configurable predicate ---------------

def make_predicate(seat: str, facing: str):
    """Build a predicate for: `seat` facing `facing` (e.g. CO facing 4B).

    The player must have been the previous aggressor. E.g. facing 4B means
    the player 3-bet and now faces a 4-bet back. Facing 3B means the player
    opened and now faces a 3-bet (or is squeezed after opening).
    """
    prior_raises_needed = FACING_TO_PRIOR_RAISES.get(facing)
    player_raise_level = prior_raises_needed - 1 if prior_raises_needed else None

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
ALL_FACING = list(FACING_TO_PRIOR_RAISES.keys())
ALL_ACTIONS = list(ACTION_NAMES.keys())


def main():
    parser = argparse.ArgumentParser(
        description="HRC node locker — apply freq-lock deviations across matching nodes",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""examples:
  py nodelocker.py --seat UTG --facing 3B --action fold --deviation 5
  py nodelocker.py --seat BB --facing 4B --action fold --deviation 10
  py nodelocker.py --seat SB --facing R --action call --deviation -3
  py nodelocker.py --seat UTG --facing 3B --dry-run""",
    )
    parser.add_argument("export", nargs="?",
                        default="C:/Users/sergi/HoldemResources/SavedHands/6max.zip")
    parser.add_argument("--seat", required=True, choices=ALL_SEATS,
                        help="Leaky player's seat")
    parser.add_argument("--facing", required=True, choices=ALL_FACING,
                        help="What the player is facing (R=open, 3B=3-bet, 4B=4-bet, 5B=5-bet)")
    parser.add_argument("--action", default="fold", choices=ALL_ACTIONS,
                        help="Which action to deviate (default: fold)")
    parser.add_argument("--deviation", type=float, default=5.0,
                        help="Deviation in percentage points (default: +5)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Navigate and show what would be locked, but don't apply")
    parser.add_argument("--solve", action="store_true",
                        help="Run Nash solve after all locks")
    args = parser.parse_args()

    tree = ExportTree(args.export)
    predicate = make_predicate(args.seat, args.facing)
    targets = tree.find_targets(predicate)
    print(f"Found {len(targets)} {args.seat} facing {args.facing} nodes")

    if not targets:
        return

    hrc = HRC.connect()
    tv = _get_tv(hrc)

    if not args.dry_run:
        lock_intermediate_ranges(hrc, tv, targets)

    succeeded = 0
    failed = 0
    for ti, t in enumerate(targets):
        steps_str = " > ".join(f"{s.seat}-{s.letter}" for s in t.nav_steps)
        print(f"\n[{ti+1}/{len(targets)}] node={t.nid}  nav=[{steps_str}]")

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
                succeeded += 1
            else:
                failed += 1

    print(f"\n{'='*50}")
    print(f"Freq-locks: {succeeded} applied, {failed} failed, {len(targets)} total")

    if args.solve and not args.dry_run and succeeded > 0:
        print("\nRunning Nash solve...")
        ok = hrc.run_nash_and_wait(timeout=600)
        print("Solve complete" if ok else "Solve timed out")


if __name__ == "__main__":
    main()
