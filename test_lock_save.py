"""
Mini end-to-end: type freq value, OK, Save As, exit.
Proves lock persists to file without running full solve.
"""
import sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop
from pywinauto.mouse import click
from pywinauto.keyboard import send_keys


def find_freq_dialog():
    for w in Desktop(backend="uia").windows():
        if w.class_name() != "SWT_Window0" or "HRC" not in (w.window_text() or ""):
            continue
        app = Application(backend="uia").connect(handle=w.handle)
        dlg_root = app.window(handle=w.handle)
        for d in dlg_root.descendants(control_type="Window"):
            for t in d.descendants(control_type="Text"):
                if "Configure target frequencies" in (t.window_text() or ""):
                    return d, dlg_root
    return None, None


def find_main_dlg():
    win = next(
        (w for w in Desktop(backend="uia").windows()
         if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or "")),
        None,
    )
    app = Application(backend="uia").connect(handle=win.handle)
    return app.window(handle=win.handle)


def main():
    freq_dlg, main_dlg = find_freq_dialog()
    if not freq_dlg:
        print("Freq lock dialog not open. Please open it first.")
        return
    r = freq_dlg.rectangle()
    print(f"Freq dialog rect: {r}")

    # Click folds cell
    col_x = r.left + 395
    row_y = r.top + 214
    freq_dlg.set_focus()
    time.sleep(0.3)
    click(coords=(col_x, row_y))
    time.sleep(0.4)

    # Type value, commit with Tab
    print("Typing 78.2 ...")
    send_keys("78.2")
    time.sleep(0.3)
    send_keys("{TAB}")
    time.sleep(0.3)

    # Click OK
    ok = None
    for b in freq_dlg.descendants(control_type="Button"):
        if b.window_text() == "OK":
            ok = b; break
    if not ok:
        print("OK button not found")
        return
    print("Clicking OK on freq-lock dialog")
    ok.click_input()
    time.sleep(1.0)

    # HRC might pop a "run Nash?" prompt — check for any new dialog
    # Don't solve: just Save As immediately
    main_dlg = find_main_dlg()
    main_dlg.set_focus()
    time.sleep(0.3)
    print("Sending Ctrl+Alt+S (Save As)")
    send_keys("^%s")  # Ctrl+Alt+S
    time.sleep(1.5)

    # Expect a file dialog. Type the filename (HRC should default to saved-hands folder).
    fname = "Hand_locked_test.hrcz"
    print(f"Typing filename: {fname}")
    send_keys(fname, with_spaces=True)
    time.sleep(0.3)
    send_keys("{ENTER}")
    time.sleep(2.0)

    # Handle potential "overwrite?" dialog (file probably doesn't exist, but just in case)
    # send Enter to accept
    send_keys("{ENTER}")
    print("Done. Check SavedHands folder for Hand_locked_test.hrcz")


if __name__ == "__main__":
    main()
