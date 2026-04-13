"""
Dump every row of the Strategy Table with all columns: Action, Amt, Player, Range.
"""
import sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop


def find_main():
    win = next(
        (w for w in Desktop(backend="uia").windows()
         if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or "")),
        None,
    )
    app = Application(backend="uia").connect(handle=win.handle)
    return app.window(handle=win.handle)


def main():
    dlg = find_main()

    # Gather all TreeItems and all nearby Texts/Edits
    rows = {}  # keyed by (top, bottom)
    for c in dlg.descendants():
        try:
            ct = c.element_info.control_type or "?"
            t = (c.window_text() or "").strip()
            r = c.rectangle()
        except Exception:
            continue
        # Only rows in the strategy table's y range (from previous dump, y 582-1030 area)
        if not (580 < r.top < 1040):
            continue
        if ct in ("TreeItem", "Text", "Edit", "DataItem"):
            key = r.top
            rows.setdefault(key, []).append((r.left, ct, t[:80]))

    print(f"Collected {len(rows)} row-level y positions.\n")
    # Sort rows by y
    for top in sorted(rows.keys()):
        cells = sorted(rows[top])
        # keep only interesting (non-empty and within the strategy table x-range ~818-1474)
        filtered = [(x, ct, t) for (x, ct, t) in cells if 810 < x < 1475 and (t or ct == "TreeItem")]
        if filtered:
            print(f"y={top}:")
            for (x, ct, t) in filtered:
                print(f"   x={x:<5} [{ct:<10}] {t!r}")


if __name__ == "__main__":
    main()
