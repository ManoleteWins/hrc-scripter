"""
Postflop navigation templates.

Each scenario defines a path through the postflop tree as a list of steps.
Steps reference the aggressor (A) or defender (D), and the walker resolves
these to actual seats based on preflop context.

Step types:
  ("A", "B")  — find aggressor's bet, expand
  ("D", "C")  — find defender's call, expand
  ("A", "X")  — find aggressor's check, expand
  ("D", "X")  — find defender's check, expand
  "XX"        — both players check (find first X, expand, find next X, expand)
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Optional

from hrc_driver import HRC


@dataclass
class PostflopScenario:
    name: str
    steps: list          # steps to navigate before the target decision
    target_role: str     # "A" or "D" — who makes the target decision
    description: str


SCENARIOS = {
    "CB": PostflopScenario(
        name="CB",
        steps=[],
        target_role="A",
        description="Aggressor's c-bet decision on flop",
    ),
    "VCB": PostflopScenario(
        name="VCB",
        steps=[("A", "B")],
        target_role="D",
        description="Defender facing c-bet on flop",
    ),
    "BARREL": PostflopScenario(
        name="BARREL",
        steps=[("A", "B"), ("D", "C")],
        target_role="A",
        description="Aggressor barrels turn after c-betting flop",
    ),
    "VBARREL": PostflopScenario(
        name="VBARREL",
        steps=[("A", "B"), ("D", "C"), ("A", "B")],
        target_role="D",
        description="Defender facing turn barrel",
    ),
    "DELAYED_CB": PostflopScenario(
        name="DELAYED_CB",
        steps=["XX"],
        target_role="A",
        description="Aggressor bets turn after flop checks through",
    ),
    "BET_VS_MISSED": PostflopScenario(
        name="BET_VS_MISSED",
        steps=[("A", "X")],
        target_role="D",
        description="Defender bets after aggressor checks (probe bet)",
    ),
    "BXB": PostflopScenario(
        name="BXB",
        steps=[("A", "B"), ("D", "C"), "XX"],
        target_role="A",
        description="Aggressor bet-check-bet: bets flop, checks turn, bets river",
    ),
    "RIVER_PROBE": PostflopScenario(
        name="RIVER_PROBE",
        steps=[("A", "B"), ("D", "C"), "XX"],
        target_role="D",
        description="Defender calls flop, turn checks through, bets river",
    ),
    "RIVER_BARREL": PostflopScenario(
        name="RIVER_BARREL",
        steps=[("A", "B"), ("D", "C"), ("A", "B"), ("D", "C")],
        target_role="A",
        description="Aggressor bets flop, turn, and river",
    ),
    "VRIVER_BARREL": PostflopScenario(
        name="VRIVER_BARREL",
        steps=[("A", "B"), ("D", "C"), ("A", "B"), ("D", "C"), ("A", "B")],
        target_role="D",
        description="Defender facing river barrel (3 streets of betting)",
    ),
}


def _item_letter(it) -> str:
    return (it.window_text() or "").strip()


def _ocr_seat(it) -> Optional[str]:
    text = HRC.ocr_freq_from_tree_item(it, raw_text=True)
    if text:
        m = re.search(r"(UTG|HJ|CO|BU|SB|BB)", text)
        return m.group(1) if m else None
    return None


def _ocr_freq(it) -> Optional[float]:
    return HRC.ocr_freq_from_tree_item(it)


def _is_postflop(it) -> bool:
    """Check if a TreeItem is a postflop node by looking for FLOP/TURN/RIVER in OCR."""
    text = HRC.ocr_freq_from_tree_item(it, raw_text=True) or ""
    return any(s in text.upper() for s in ("FLOP", "TURN", "RIVER"))


def _find_item_by_seat_letter(items, seat: str, letter: str) -> Optional[object]:
    """Find a child matching seat+letter. Uses OCR for seat on postflop items."""
    for item in items:
        if _item_letter(item) != letter:
            continue
        text = HRC.ocr_freq_from_tree_item(item, raw_text=True) or ""
        if not any(s in text.upper() for s in ("FLOP", "TURN", "RIVER")):
            continue
        m = re.search(r"(UTG|HJ|CO|BU|SB|BB)", text)
        if m and m.group(1) == seat:
            return item
    return None


def _find_item_by_letter(items, letter: str) -> Optional[object]:
    """Find first postflop child matching letter."""
    for item in items:
        if _item_letter(item) != letter:
            continue
        text = HRC.ocr_freq_from_tree_item(item, raw_text=True) or ""
        if any(s in text.upper() for s in ("FLOP", "TURN", "RIVER")):
            return item
    return None


def walk_postflop(scenario: PostflopScenario, flop_items: list,
                  aggressor_seat: str, defender_seat: str,
                  target_action_letter: str = "F",
                  on_target=None) -> list:
    """
    Walk the postflop tree following the scenario template.

    Args:
        scenario: the postflop scenario to follow
        flop_items: TreeItem children at flop level
        aggressor_seat: preflop aggressor's seat name
        defender_seat: target player's seat name
        target_action_letter: letter to match for the target action (F=fold, C=call, etc.)
        on_target: callback(item, freq, letter) called immediately when a target is found.
                   If provided, the lock is applied while the item is live.

    Returns:
        list of (tree_item, ocr_freq, letter) for matching target actions
    """
    role_to_seat = {"A": aggressor_seat, "D": defender_seat}
    current_items = flop_items

    for step in scenario.steps:
        if step == "XX":
            # Both check — find any X, expand, find next X, expand
            x1 = _find_item_by_letter(current_items, "X")
            if x1 is None:
                return []
            x1.expand()
            time.sleep(0.6)
            sub_items = x1.children()
            x2 = _find_item_by_letter(sub_items, "X")
            if x2 is None:
                return []
            x2.expand()
            time.sleep(0.6)
            current_items = x2.children()
        else:
            role, action = step
            seat = role_to_seat[role]
            found = _find_item_by_seat_letter(current_items, seat, action)
            if found is None:
                # Check if any item with this letter exists at current level
                has_action_here = any(_item_letter(ci) == action for ci in current_items)
                if has_action_here:
                    # Action exists but seat didn't match — try without seat (heads-up)
                    found = _find_item_by_letter(current_items, action)
                else:
                    # OOP fallback: no action at this level, try behind X items
                    for ci in current_items:
                        if _item_letter(ci) == "X":
                            ci.expand()
                            time.sleep(0.6)
                            sub = ci.children()
                            found = _find_item_by_seat_letter(sub, seat, action)
                            if found is None:
                                found = _find_item_by_letter(sub, action)
                            if found is not None:
                                break
            if found is None:
                return []
            found.expand()
            time.sleep(0.6)
            current_items = found.children()

    # At the target level: find items matching target_role's seat + action letter
    target_seat = role_to_seat[scenario.target_role]

    def _scan_items(items):
        results = []
        for item in items:
            letter = _item_letter(item)
            if letter != target_action_letter:
                continue
            item.select()
            time.sleep(0.3)
            text = HRC.ocr_freq_from_tree_item(item, raw_text=True) or ""
            if not any(s in text.upper() for s in ("FLOP", "TURN", "RIVER")):
                continue
            seat_m = re.search(r"(UTG|HJ|CO|BU|SB|BB)", text)
            if seat_m and seat_m.group(1) == target_seat:
                freq_m = re.search(r"([\d.]+)%", text)
                freq = float(freq_m.group(1)) if freq_m else None
                if on_target:
                    on_target(item, freq, letter)
                results.append((item, freq, letter))
        return results

    results = _scan_items(current_items)
    if not results:
        # OOP fallback: target might be behind an X at this level
        for ci in current_items:
            if _item_letter(ci) == "X":
                ci.expand()
                time.sleep(0.6)
                sub = ci.children()
                results = _scan_items(sub)
                if results:
                    break

    return results
