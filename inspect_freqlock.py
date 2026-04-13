"""
Deep-dump the Configure-target-frequencies dialog.
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop

def main():
    # Dialog is a child of the main SWT_Window0
    main_win = next(
        (w for w in Desktop(backend="uia").windows()
         if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or "")),
        None,
    )
    if not main_win:
        print("HRC not found")
        return

    app = Application(backend="uia").connect(handle=main_win.handle)
    dlg_root = app.window(handle=main_win.handle)

    # Find the freq-lock child dialog by its title
    freq = None
    for d in dlg_root.descendants(control_type="Window"):
        try:
            if "frequenc" in (d.window_text() or "").lower():
                freq = d
                break
        except Exception:
            continue
        # Some dialogs have empty titles; check one of their text children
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
        print("Freq-lock dialog not found. All child windows:")
        for d in dlg_root.descendants(control_type="Window"):
            print(f"  {d.window_text()!r}")
        return

    print(f"Freq-lock dialog rect: {freq.rectangle()}")

    # Dump every descendant with readable info
    print("\n=== All controls with text or input ===\n")
    for c in freq.descendants():
        try:
            ct = c.element_info.control_type
            t = c.window_text() or ""
            r = c.rectangle()
            aid = c.element_info.automation_id or ""
        except Exception:
            continue
        if ct in ("Edit", "Button", "CheckBox", "ComboBox", "Text", "Slider", "Spinner"):
            print(f"  [{ct:<10}] aid={aid:<10} rect={r}  text={t!r}")


if __name__ == "__main__":
    main()
