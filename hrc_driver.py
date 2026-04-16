"""
HRC UI automation driver. Primitives only; orchestration lives elsewhere.

All functions require HRC to be running and reachable via UIA.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Optional

import asyncio

from PIL import Image, ImageGrab
from pywinauto import Application, Desktop
from pywinauto.keyboard import send_keys
from pywinauto.mouse import click

try:
    import winocr
    _HAS_WINOCR = True
except ImportError:
    _HAS_WINOCR = False


FREQ_PATTERN = re.compile(
    r"(?P<action>folds|checks|calls|raises|bets|all-in|all in|shoves)"
    r"(?:\s+(?P<size>[\d\.]+(?:bb|x|%|BB)?))?"
    r"\s*\((?P<freq>[\d\.]+)%\)",
    re.IGNORECASE,
)

# The freq-lock dialog's Action|TargetFreq|Edge table:
# - click column x = dialog.left + COL_TF_X
# - rows start at dialog.top + ROW0_Y, stride ROW_STRIDE
COL_TF_X = 265
ROW0_Y = 140
ROW_STRIDE = 25


@dataclass
class ActionFreq:
    action: str       # folds|checks|calls|raises|bets...
    size: Optional[str]
    freq: float       # 0-100


@dataclass
class RangeRead:
    position: Optional[str]
    actions: list[ActionFreq]
    raw: str


class HRC:
    def __init__(self, main_dlg, app):
        self._dlg = main_dlg
        self._app = app

    @classmethod
    def connect(cls) -> "HRC":
        for w in Desktop(backend="uia").windows():
            if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or ""):
                app = Application(backend="uia").connect(handle=w.handle)
                return cls(app.window(handle=w.handle), app)
        raise RuntimeError("HRC window not found. Is HRC open?")

    # ---------------- Range reading ----------------

    def _range_edit_text(self) -> Optional[str]:
        for e in self._dlg.descendants(control_type="Edit"):
            try:
                txt = e.window_text() or ""
            except Exception:
                continue
            if "%" in txt and FREQ_PATTERN.search(txt):
                return txt
        return None

    @staticmethod
    def parse_range(text: str) -> RangeRead:
        position = None
        m = re.match(r"\s*([A-Za-z0-9+]+)\s*:", text)
        if m:
            position = m.group(1)
        actions = []
        for mm in FREQ_PATTERN.finditer(text):
            actions.append(ActionFreq(
                action=mm.group("action").lower(),
                size=mm.group("size"),
                freq=float(mm.group("freq")),
            ))
        return RangeRead(position=position, actions=actions, raw=text)

    def read_range(self) -> Optional[RangeRead]:
        txt = self._range_edit_text()
        if txt is None:
            return None
        return self.parse_range(txt)

    # ---------------- OCR freq reading (postflop) ----------------

    @staticmethod
    def ocr_freq_from_tree_item(tree_item, raw_text: bool = False):
        """Screenshot the row around a TreeItem and OCR the frequency.
        Returns the percentage (0-100) or None if OCR fails.
        If raw_text=True, returns the raw OCR string instead."""
        if not _HAS_WINOCR:
            return None
        rect = tree_item.rectangle()
        img = ImageGrab.grab(bbox=(rect.left - 20, rect.top - 2,
                                   rect.left + 400, rect.bottom + 2))
        img = img.resize((img.width * 3, img.height * 3), Image.NEAREST)

        async def _ocr():
            return await winocr.recognize_pil(img, "en")
        result = asyncio.run(_ocr())

        if raw_text:
            return result.text

        m = re.search(r"([\d.]+)%", result.text)
        return float(m.group(1)) if m else None

    # ---------------- Tree navigation ----------------

    def focus_main(self, settle: float = 0.4):
        self._dlg.set_focus()
        time.sleep(settle)

    def nav(self, key: str, n: int = 1, delay: float = 0.12):
        """Send a nav key (DOWN|UP|RIGHT|LEFT|HOME|END|ENTER) n times to focused widget."""
        self.focus_main(settle=0.3)
        for _ in range(n):
            send_keys("{" + key + "}")
            time.sleep(delay)

    # ---------------- Freq-lock dialog ----------------

    def _find_freq_dialog(self):
        for d in self._dlg.descendants(control_type="Window"):
            for t in d.descendants(control_type="Text"):
                if "Configure target frequencies" in (t.window_text() or ""):
                    return d
        return None

    def open_freq_lock_dialog(self, timeout: float = 3.0) -> bool:
        """Requires an Outline node to be selected."""
        self.focus_main(settle=0.5)
        send_keys("+{F10}")
        time.sleep(0.7)
        for _ in range(6):
            send_keys("{DOWN}")
            time.sleep(0.08)
        send_keys("{ENTER}")

        deadline = time.time() + timeout
        while time.time() < deadline:
            if self._find_freq_dialog():
                return True
            time.sleep(0.2)
        return False

    def toggle_range_lock(self, tree_item=None) -> None:
        """Toggle lock/unlock range on the currently selected Outline node.
        If tree_item is provided, keyboard collapse+expand to restore the tree."""
        self.focus_main(settle=0.5)
        send_keys("+{F10}")
        time.sleep(0.7)
        for _ in range(7):
            send_keys("{DOWN}")
            time.sleep(0.08)
        send_keys("{ENTER}")
        time.sleep(0.8)
        if tree_item is not None:
            tree_item.click_input()
            time.sleep(0.3)
            send_keys("{LEFT}")
            time.sleep(0.3)
            send_keys("{RIGHT}")
            time.sleep(0.5)

    def apply_freq_lock(self, targets: dict[int, float]) -> None:
        """
        targets: {row_index: target_pct}. Row index 0 = top row in the freq dialog
        (fold=0, call/check=1, raise(s)=2+).
        Values are percentages (0-100). Clicks the first cell, arrows to target row,
        types value, then clicks OK.
        """
        dlg = self._find_freq_dialog()
        if not dlg:
            raise RuntimeError("Freq lock dialog not open")
        r = dlg.rectangle()
        dlg.set_focus()
        time.sleep(0.3)

        # Click the fold row's Target Frequency cell to establish focus
        click(coords=(r.left + COL_TF_X, r.top + ROW0_Y))
        time.sleep(0.35)

        for row, pct in sorted(targets.items()):
            # Arrow down from row 0 to the target row
            for _ in range(row):
                send_keys("{DOWN}")
                time.sleep(0.08)
            send_keys(f"{pct:.2f}")
            time.sleep(0.15)
            send_keys("{TAB}")
            time.sleep(0.2)
            # Reset to row 0 for next target
            for _ in range(row):
                send_keys("{UP}")
                time.sleep(0.08)

        # OK
        for b in dlg.descendants(control_type="Button"):
            if b.window_text() == "OK":
                b.click_input()
                return
        raise RuntimeError("OK button not found in freq lock dialog")

    def cancel_freq_lock(self):
        dlg = self._find_freq_dialog()
        if not dlg:
            return
        for b in dlg.descendants(control_type="Button"):
            if b.window_text() == "Cancel":
                b.click_input()
                return

    # ---------------- Nash solve ----------------

    def _solve_progress_active(self) -> bool:
        for d in self._dlg.descendants(control_type="Window"):
            btns = {b.window_text() for b in d.descendants(control_type="Button")}
            if "Details >>" in btns or "Run in Background" in btns:
                return True
        return False

    def run_nash_and_wait(self, timeout: float = 300.0,
                         ci_target: Optional[float] = None) -> bool:
        """
        Alt+R → optionally set CI Target → click OK → poll until done.

        Robust to very fast solves: also treats range-text change + stability
        as completion signal, in case we miss the progress dialog window.
        Returns True on completion.
        """
        before_range = self._range_edit_text() or ""
        self._dlg.set_focus()
        time.sleep(0.5)
        # Try menu bar: click "Run" menu then "Nash Calculation"
        for mb in self._dlg.descendants(control_type="MenuBar"):
            for mi in mb.descendants(control_type="MenuItem"):
                if mi.window_text() == "Run":
                    mi.click_input()
                    time.sleep(0.5)
                    for sub in self._dlg.descendants(control_type="MenuItem"):
                        txt = sub.window_text() or ""
                        if "Nash" in txt:
                            sub.click_input()
                            time.sleep(1.5)
                            break
                    break
            break

        nash = None
        for d in self._dlg.descendants(control_type="Window"):
            texts = [t.window_text() or "" for t in d.descendants(control_type="Text")]
            if any("Configure target frequencies" in x for x in texts):
                continue
            buttons = [b.window_text() or "" for b in d.descendants(control_type="Button")]
            if "OK" in buttons and "Cancel" in buttons:
                nash = d
                break
        if not nash:
            raise RuntimeError("Nash config dialog not found after Alt+R")

        if ci_target is not None:
            for e in nash.descendants(control_type="Edit"):
                try:
                    val = e.window_text() or ""
                    if val.replace(".", "").replace(",", "").strip().isdigit():
                        e.set_focus()
                        time.sleep(0.2)
                        send_keys("^a")
                        time.sleep(0.1)
                        send_keys(str(ci_target))
                        time.sleep(0.2)
                        break
                except Exception:
                    continue

        for b in nash.descendants(control_type="Button"):
            if b.window_text() == "OK":
                b.click_input()
                break

        start = time.time()
        solve_started = False
        stable_since = None
        last_range = before_range
        while time.time() - start < timeout:
            running = self._solve_progress_active()
            if running:
                solve_started = True
                stable_since = None
            elif solve_started:
                return True
            else:
                # Fallback: if we never saw the dialog (very fast solve),
                # detect via range-text change then stability for 1.5s.
                cur = self._range_edit_text() or ""
                if cur != before_range and cur == last_range:
                    if stable_since is None:
                        stable_since = time.time()
                    elif time.time() - stable_since > 1.5:
                        return True
                else:
                    stable_since = None
                last_range = cur
            time.sleep(0.4)
        return False

    # ---------------- Save/Load ----------------

    def save_as(self, filename: str):
        """Ctrl+Alt+S, type filename, Enter. filename should be basename, not full path."""
        self.focus_main(settle=0.3)
        send_keys("^%s")
        time.sleep(1.5)
        # Clear any pre-filled text and type new name
        send_keys("^a")
        time.sleep(0.1)
        send_keys(filename, with_spaces=True)
        time.sleep(0.2)
        send_keys("{ENTER}")
        time.sleep(2.0)

    def load_hand(self, full_path: str):
        self.focus_main(settle=0.3)
        send_keys("^l")  # Ctrl+L
        time.sleep(1.5)
        send_keys("^a")
        time.sleep(0.1)
        send_keys(full_path, with_spaces=True)
        time.sleep(0.2)
        send_keys("{ENTER}")
        time.sleep(2.5)
