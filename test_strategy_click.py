"""
Click each Strategy Table row, read Range after each click. Confirms coordination.
"""
import sys, io, time, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop
from hrc_driver import HRC, FREQ_PATTERN


def main():
    hrc = HRC.connect()
    dlg = hrc._dlg

    # Collect TreeItems in the Strategy Table y range
    rows = []
    for c in dlg.descendants(control_type="TreeItem"):
        try:
            r = c.rectangle()
            t = (c.window_text() or "").strip()
        except Exception:
            continue
        if 580 < r.top < 1040 and 810 < r.left < 1475:
            rows.append((r.top, r.left, t, c))

    rows.sort()
    print(f"Found {len(rows)} tree rows\n")

    for idx, (top, left, action, ctrl) in enumerate(rows):
        try:
            ctrl.click_input()
        except Exception as e:
            print(f"[{idx}] click failed: {e}")
            continue
        time.sleep(0.4)
        rng = hrc.read_range()
        depth = (left - 860) // 20
        if rng:
            actions_str = ", ".join(
                f"{a.action}{(' '+a.size) if a.size else ''}={a.freq}%" for a in rng.actions
            )
            print(f"[{idx:>2}] depth={depth} action={action:<3} pos={rng.position}  [{actions_str}]")
        else:
            print(f"[{idx:>2}] depth={depth} action={action:<3} (no range read)")


if __name__ == "__main__":
    main()
