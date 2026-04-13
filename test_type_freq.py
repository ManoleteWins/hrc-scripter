"""
Safe test: click folds row, type 78.2, read back the Edit, then Cancel the dialog.
No lock actually committed.
"""
import sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop
from pywinauto.mouse import click
from pywinauto.keyboard import send_keys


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
                return d
    return None


def main():
    dlg = find_dialog()
    if not dlg:
        print("Dialog not found; is it still open?")
        return
    r = dlg.rectangle()
    print(f"Dialog rect: {r}")

    # Click folds-row Target Frequency cell
    col_x = r.left + 395
    row_y = r.top + 214  # folds row (row 0)
    dlg.set_focus()
    time.sleep(0.3)
    print(f"Click folds cell at ({col_x}, {row_y})")
    click(coords=(col_x, row_y))
    time.sleep(0.4)

    # Type the value
    value = "78.2"
    print(f"Typing {value!r}")
    send_keys(value)
    time.sleep(0.3)

    # Read back the inline editor
    dlg2 = find_dialog()
    editor = None
    for e in dlg2.descendants(control_type="Edit"):
        rect = e.rectangle()
        # inline editor sits near row y and is narrow-ish
        if r.top + 200 < rect.top < r.top + 230:
            editor = e
            break
    if editor:
        print(f"Inline editor text: {editor.window_text()!r}")
    else:
        print("Could not locate inline editor after typing")

    # Cancel without applying
    time.sleep(0.3)
    send_keys("{ESC}")
    time.sleep(0.2)
    # Click Cancel button
    for b in dlg2.descendants(control_type="Button"):
        if b.window_text() == "Cancel":
            print("Clicking Cancel")
            b.click_input()
            break


if __name__ == "__main__":
    main()
