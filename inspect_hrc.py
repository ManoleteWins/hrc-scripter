"""
Inspector: connect to HRC and dump its UIA control tree.
Run with HRC already open on any hand.
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop

def main():
    # Match HRC strictly: SWT_Window0 class + title containing "HRC"
    candidates = [
        w for w in Desktop(backend="uia").windows()
        if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or "")
    ]
    if not candidates:
        print("HRC window not found. Is it open?")
        return

    win = candidates[0]
    print(f"HRC window: {win.window_text()!r}  class={win.class_name()}  handle={win.handle}")
    print("-" * 70)

    app = Application(backend="uia").connect(handle=win.handle)
    dlg = app.window(handle=win.handle)
    dlg.print_control_identifiers(depth=6, filename="hrc_controls.txt")
    print("Full tree (depth=6) written to hrc_controls.txt")

    with open("hrc_controls.txt", "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    print(f"\nTotal lines: {len(lines)}")
    print("\n--- First 120 lines ---")
    print("".join(lines[:120]))

if __name__ == "__main__":
    main()
