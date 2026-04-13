"""
Apply freq lock, OK, then Alt+R to invoke Nash. Capture whatever dialog appears
so we can understand solve-configuration + progress structure.
Then abort to avoid a long solve.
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
                    return d
    return None


def find_main():
    win = next(
        (w for w in Desktop(backend="uia").windows()
         if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or "")),
        None,
    )
    app = Application(backend="uia").connect(handle=win.handle)
    return app.window(handle=win.handle)


def dump_all_open_dialogs(label):
    print(f"\n=== {label} ===")
    main = find_main()
    for d in main.descendants(control_type="Window"):
        try:
            texts = [t.window_text() for t in d.descendants(control_type="Text")
                     if (t.window_text() or "").strip()]
            buttons = [b.window_text() for b in d.descendants(control_type="Button")
                       if (b.window_text() or "").strip()]
            if texts or buttons:
                r = d.rectangle()
                print(f"\n  Dialog rect={r}")
                print(f"  Texts: {texts[:6]}")
                print(f"  Buttons: {buttons}")
        except Exception:
            pass
    # Also list top-level SWT popups (Nash progress might be top-level)
    for w in Desktop(backend="uia").windows():
        if w.class_name() == "SWT_Window0" and w.handle != main.handle:
            try:
                t = w.window_text() or ""
                print(f"  Top-level SWT popup: {t!r}")
            except Exception:
                pass


def main():
    freq = find_freq_dialog()
    if not freq:
        print("Freq dialog not open; aborting")
        return

    r = freq.rectangle()
    freq.set_focus()
    time.sleep(0.3)

    print("Apply folds=78.2")
    click(coords=(r.left + 395, r.top + 214))
    time.sleep(0.3)
    send_keys("78.2")
    time.sleep(0.2)
    send_keys("{TAB}")
    time.sleep(0.2)

    # OK
    for b in freq.descendants(control_type="Button"):
        if b.window_text() == "OK":
            b.click_input()
            break
    time.sleep(1.0)

    # Dump what's open right after OK (maybe an auto-prompt?)
    dump_all_open_dialogs("After Freq-Lock OK (before Alt+R)")

    # Press Alt+R
    main = find_main()
    main.set_focus()
    time.sleep(0.4)
    print("\nSending Alt+R (Run Nash)")
    send_keys("%r")
    time.sleep(1.5)

    dump_all_open_dialogs("After Alt+R — expect Nash config dialog")

    # Try to cancel whatever opened, to avoid a long solve
    print("\nLooking for Cancel button to abort...")
    main = find_main()
    cancelled = False
    for d in main.descendants(control_type="Window"):
        for b in d.descendants(control_type="Button"):
            if b.window_text() == "Cancel":
                try:
                    b.click_input()
                    print("Clicked Cancel")
                    cancelled = True
                    break
                except Exception:
                    pass
        if cancelled:
            break
    if not cancelled:
        print("No Cancel button found. Sending Escape.")
        send_keys("{ESC}")


if __name__ == "__main__":
    main()
