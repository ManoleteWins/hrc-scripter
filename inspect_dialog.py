"""
Inspect any open dialog (frequency lock dialog, specifically).
Lists all top-level UIA windows and dumps each one's controls.
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop

def main():
    print("All top-level UIA windows with titles:\n")
    wins = Desktop(backend="uia").windows()
    for w in wins:
        try:
            t = w.window_text() or ""
            if t.strip():
                print(f"  [{w.class_name():<30}] handle={w.handle:>8}  {t!r}")
        except Exception:
            continue

    print("\n\nDumping any window whose class starts with SWT_ or whose title looks like a dialog:\n")
    for w in wins:
        try:
            cn = w.class_name() or ""
            t = w.window_text() or ""
            if not (cn.startswith("SWT_") or "lock" in t.lower() or "frequency" in t.lower()):
                continue
            print(f"\n=== {cn}  {t!r} ===")
            app = Application(backend="uia").connect(handle=w.handle)
            dlg = app.window(handle=w.handle)
            fname = f"dump_{w.handle}.txt"
            dlg.print_control_identifiers(depth=8, filename=fname)
            with open(fname, "r", encoding="utf-8", errors="replace") as f:
                print(f.read()[:8000])
        except Exception as e:
            print(f"  error: {e}")

if __name__ == "__main__":
    main()
