"""
Dump absolutely every descendant of the freq-lock dialog.
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop

def main():
    main_win = next(
        (w for w in Desktop(backend="uia").windows()
         if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or "")),
        None,
    )
    app = Application(backend="uia").connect(handle=main_win.handle)
    dlg_root = app.window(handle=main_win.handle)

    freq = None
    for d in dlg_root.descendants(control_type="Window"):
        try:
            for t in d.descendants(control_type="Text"):
                if "Configure target frequencies" in (t.window_text() or ""):
                    freq = d
                    break
            if freq:
                break
        except Exception:
            pass

    if not freq:
        print("Freq-lock dialog not found")
        return

    print(f"Dialog rect: {freq.rectangle()}")
    print("\n=== ALL descendants ===\n")
    for c in freq.descendants():
        try:
            ct = c.element_info.control_type or "?"
            t = c.window_text() or ""
            r = c.rectangle()
            aid = c.element_info.automation_id or ""
            cn = c.class_name() or ""
            print(f"  [{ct:<12}] class={cn:<30} aid={aid:<10} rect={r}  text={t[:80]!r}")
        except Exception as e:
            print(f"  err: {e}")


if __name__ == "__main__":
    main()
