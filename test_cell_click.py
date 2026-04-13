"""
Click into a Target Frequency cell of the freq-lock dialog, then dump again
to see if an inline Edit control materialized.
"""
import sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop
from pywinauto.mouse import click


def find_dialog():
    main_win = next(
        (w for w in Desktop(backend="uia").windows()
         if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or "")),
        None,
    )
    app = Application(backend="uia").connect(handle=main_win.handle)
    dlg_root = app.window(handle=main_win.handle)
    for d in dlg_root.descendants(control_type="Window"):
        for t in d.descendants(control_type="Text"):
            if "Configure target frequencies" in (t.window_text() or ""):
                return d, dlg_root
    return None, dlg_root


def dump_descendants(node, label):
    print(f"\n=== {label} ===")
    for c in node.descendants():
        try:
            ct = c.element_info.control_type or "?"
            t = c.window_text() or ""
            r = c.rectangle()
            aid = c.element_info.automation_id or ""
            cn = c.class_name() or ""
            print(f"  [{ct:<10}] class={cn:<20} aid={aid:<10} rect={r}  text={t[:60]!r}")
        except Exception:
            pass


def main():
    dlg, _ = find_dialog()
    if not dlg:
        print("Dialog not found")
        return
    r = dlg.rectangle()
    print(f"Dialog rect: {r}")

    # Table rows roughly start at dialog.top+205 (screenshot-derived), each ~25 tall.
    # Target Frequency column center: dialog.left + 395 (out of 700 wide).
    # Action / row1 "folds" row baseline near y ~ top + 214 in screenshot.
    # Let's click on row 1 (folds), target-freq column.
    col_x = r.left + 395
    row_y = r.top + 214

    print(f"Clicking row 1 (folds) Target-Freq cell at ({col_x}, {row_y})")
    dlg.set_focus()
    time.sleep(0.3)
    click(coords=(col_x, row_y))
    time.sleep(0.5)

    # Re-find dialog and dump
    dlg2, _ = find_dialog()
    if dlg2:
        dump_descendants(dlg2, "After click into row 1")


if __name__ == "__main__":
    main()
