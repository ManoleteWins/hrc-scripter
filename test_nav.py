"""
Navigation test: press Down arrow N times and read the Range edit after each press.
If the text changes, keyboard navigation works.

Pre-requisite: user has clicked the Outline tree so it has focus.
"""
import sys, io, re, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop
from pywinauto.keyboard import send_keys

FREQ_PATTERN = re.compile(
    r"(?P<action>folds|checks|calls|raises|bets|all-in|all in|shoves)"
    r"(?:\s+(?P<size>[\d\.]+(?:bb|x|%|BB)?))?"
    r"\s*\((?P<freq>[\d\.]+)%\)",
    re.IGNORECASE,
)


def find_hrc():
    for w in Desktop(backend="uia").windows():
        if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or ""):
            return w
    return None


def find_range_edit(dlg):
    for edit in dlg.descendants(control_type="Edit"):
        try:
            txt = edit.window_text() or ""
        except Exception:
            continue
        if "%" in txt and FREQ_PATTERN.search(txt):
            return edit
    return None


def read_range(edit):
    try:
        return edit.window_text() or ""
    except Exception:
        return ""


def main():
    win = find_hrc()
    if not win:
        print("HRC not found")
        return
    app = Application(backend="uia").connect(handle=win.handle)
    dlg = app.window(handle=win.handle)
    edit = find_range_edit(dlg)
    if not edit:
        print("Range edit not found")
        return

    print("Initial state:")
    print(f"  {read_range(edit)!r}\n")

    dlg.set_focus()
    time.sleep(0.8)  # let focus settle; Outline should regain its last focus
    print("Focus returned to HRC. Sending keys...\n")

    for i in range(8):
        send_keys("{DOWN}")
        time.sleep(0.4)
        txt = read_range(edit)
        print(f"After Down #{i+1}: {txt!r}")

    print("\nNow trying Right (expand) / Left (collapse):")
    send_keys("{RIGHT}")
    time.sleep(0.3)
    print(f"After Right: {read_range(edit)!r}")
    send_keys("{DOWN}")
    time.sleep(0.3)
    print(f"After Right+Down: {read_range(edit)!r}")


if __name__ == "__main__":
    main()
