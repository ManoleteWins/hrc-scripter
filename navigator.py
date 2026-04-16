"""
UIA navigator: given a list of NavSteps from export_parser, expand/select
through HRC's Outline to land on the target node.
"""
from __future__ import annotations

import time
from typing import Optional

from comtypes.gen import UIAutomationClient as UIA
from comtypes import cast, POINTER

from hrc_driver import HRC
from export_parser import NavStep


def _expand(it):
    elem = it.element_info.element
    pat = elem.GetCurrentPattern(UIA.UIA_ExpandCollapsePatternId)
    if not pat:
        raise RuntimeError(f"No ExpandCollapse pattern on {it}")
    p = cast(pat, POINTER(UIA.IUIAutomationExpandCollapsePattern))
    p.Expand()


def _collapse(it):
    elem = it.element_info.element
    pat = elem.GetCurrentPattern(UIA.UIA_ExpandCollapsePatternId)
    if not pat:
        return
    p = cast(pat, POINTER(UIA.IUIAutomationExpandCollapsePattern))
    p.Collapse()


def _get_items(hrc: HRC):
    return list(hrc._dlg.descendants(control_type="TreeItem"))


def _item_letter(it) -> str:
    return (it.window_text() or "").strip()


_base_x: Optional[int] = None

def _calibrate_base_x(hrc: HRC):
    global _base_x
    items = _get_items(hrc)
    if items:
        _base_x = min(it.rectangle().left for it in items)

def _item_depth(it) -> int:
    r = it.rectangle()
    base = _base_x if _base_x is not None else r.left
    return max(0, round((r.left - base) / 16))


def _item_seat(hrc: HRC, it) -> Optional[str]:
    it.select()
    time.sleep(0.3)
    rng = hrc.read_range()
    return rng.position if rng else None


def _find_child(hrc: HRC, parent_idx: int, target_seat: str, target_letter: str,
                items: list, parent_depth: int) -> Optional[int]:
    for i in range(parent_idx + 1, len(items)):
        d = _item_depth(items[i])
        if d <= parent_depth:
            break
        if d != parent_depth + 1:
            continue
        letter = _item_letter(items[i])
        if letter != target_letter:
            continue
        seat = _item_seat(hrc, items[i])
        if seat == target_seat:
            return i
    return None


def collapse_all(hrc: HRC):
    """Collapse deepest-first to reset the Outline. Gives up after a few passes."""
    for _ in range(5):
        items = _get_items(hrc)
        if not items:
            break
        _calibrate_base_x(hrc)
        expanded = []
        for it in items:
            try:
                elem = it.element_info.element
                pat = elem.GetCurrentPattern(UIA.UIA_ExpandCollapsePatternId)
                if not pat:
                    continue
                p = cast(pat, POINTER(UIA.IUIAutomationExpandCollapsePattern))
                state = p.CurrentExpandCollapseState
                if state == 1:
                    expanded.append((it, _item_depth(it)))
            except Exception:
                continue
        if not expanded:
            break
        expanded.sort(key=lambda x: -x[1])
        for it, _ in expanded:
            try:
                _collapse(it)
                time.sleep(0.2)
            except Exception:
                pass


def navigate(hrc: HRC, steps: list[NavStep], settle: float = 0.5) -> bool:
    """
    Follow NavSteps through the Outline. At each step:
      1. Find the TreeItem matching (seat, letter) at the current depth
      2. Expand it

    Returns True if all steps succeeded.
    """
    collapse_all(hrc)
    time.sleep(settle)
    _calibrate_base_x(hrc)

    current_depth = 0
    current_parent_idx = -1

    for step_i, step in enumerate(steps):
        items = _get_items(hrc)

        if current_parent_idx == -1:
            match_idx = None
            for i, it in enumerate(items):
                if _item_depth(it) != 0:
                    continue
                letter = _item_letter(it)
                if letter != step.letter:
                    continue
                seat = _item_seat(hrc, it)
                if seat == step.seat:
                    match_idx = i
                    break
        else:
            match_idx = _find_child(
                hrc, current_parent_idx, step.seat, step.letter,
                items, current_depth,
            )

        if match_idx is None:
            print(f"  FAIL at step {step_i}: could not find {step.seat}-{step.letter} "
                  f"at depth {current_depth + (0 if current_parent_idx == -1 else 1)}")
            return False

        _expand(items[match_idx])
        time.sleep(settle)

        current_parent_idx = match_idx
        current_depth = _item_depth(items[match_idx])

    return True


def navigate_and_select_target(hrc: HRC, steps: list[NavStep],
                               target_seat: str, settle: float = 0.5) -> bool:
    """
    Navigate via steps, then find and select a child with the target seat.
    This puts the Range pane on the target node's strategy.
    """
    if not navigate(hrc, steps, settle):
        return False

    items = _get_items(hrc)
    last_step = steps[-1]
    last_depth = -1
    last_idx = -1
    for i, it in enumerate(items):
        letter = _item_letter(it)
        d = _item_depth(it)
        if letter == last_step.letter and d >= 0:
            seat = _item_seat(hrc, it)
            if seat == last_step.seat:
                last_idx = i
                last_depth = d
                break

    if last_idx == -1:
        print(f"  FAIL: could not re-locate last step {last_step.seat}-{last_step.letter}")
        return False

    for i in range(last_idx + 1, len(items)):
        d = _item_depth(items[i])
        if d <= last_depth:
            break
        if d != last_depth + 1:
            continue
        seat = _item_seat(hrc, items[i])
        if seat == target_seat:
            items[i].select()
            time.sleep(0.3)
            return True

    print(f"  FAIL: could not find {target_seat} child after last step")
    return False


if __name__ == "__main__":
    from export_parser import ExportTree, utg_faces_3b

    tree = ExportTree("C:/Users/sergi/HoldemResources/SavedHands/6max.zip")
    targets = tree.find_targets(utg_faces_3b)
    print(f"{len(targets)} targets found\n")

    hrc = HRC.connect()

    t = targets[0]
    steps_str = " > ".join(f"{s.seat}-{s.letter}" for s in t.nav_steps)
    print(f"Navigating to node {t.nid}: [{steps_str}] (fold={t.fold_pct:.1f}%)")

    ok = navigate_and_select_target(hrc, t.nav_steps, t.seat)
    if ok:
        rng = hrc.read_range()
        print(f"  SUCCESS: {rng.raw.strip() if rng else '(no range)'}")
    else:
        print("  FAILED")
