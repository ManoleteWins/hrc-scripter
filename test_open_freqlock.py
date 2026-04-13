"""
Open Frequency Lock dialog blind via keyboard: Shift+F10 then Down*6 then Enter.
Pre-req: user has clicked an Outline node (it's selected).
"""
import sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop
from pywinauto.keyboard import send_keys


def find_main():
    win = next(
        (w for w in Desktop(backend="uia").windows()
         if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or "")),
        None,
    )
    app = Application(backend="uia").connect(handle=win.handle)
    return app.window(handle=win.handle)


def freq_dialog_open():
    for w in Desktop(backend="uia").windows():
        if w.class_name() != "SWT_Window0":
            continue
        try:
            for t in w.descendants(control_type="Text"):
                if "Configure target frequencies" in (t.window_text() or ""):
                    return True
        except Exception:
            pass
    return False


def main():
    dlg = find_main()
    dlg.set_focus()
    time.sleep(0.6)  # let focus settle onto last-focused child (Outline)

    print("Sending Shift+F10")
    send_keys("+{F10}")
    time.sleep(0.7)  # wait for context menu to appear

    print("Sending Down x6")
    for _ in range(6):
        send_keys("{DOWN}")
        time.sleep(0.08)
    time.sleep(0.2)

    print("Sending Enter")
    send_keys("{ENTER}")
    time.sleep(1.5)

    # Verify
    if freq_dialog_open():
        print("\n*** SUCCESS: Frequency Lock dialog is open ***")
    else:
        print("\nFAIL: no freq-lock dialog detected. Menu may have been at a different item.")


if __name__ == "__main__":
    main()
