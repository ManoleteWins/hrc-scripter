"""
Inspect the Hand menu by opening it via Alt+H, then enumerating its items.
"""
import sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop


def find_main():
    win = next(
        (w for w in Desktop(backend="uia").windows()
         if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or "")),
        None,
    )
    app = Application(backend="uia").connect(handle=win.handle)
    return app.window(handle=win.handle)


def main():
    dlg = find_main()

    # Hand MenuItem is known from earlier inspection
    hand = dlg.child_window(title="Hand", control_type="MenuItem")
    print(f"Hand menu rect: {hand.rectangle()}")

    # Expand it using UIA ExpandCollapse pattern
    try:
        hand.expand()
        print("Expanded via ExpandCollapse pattern")
    except Exception as e:
        print(f"Expand failed: {e}")
        hand.select()
    time.sleep(0.6)

    # Find submenu items
    dlg2 = find_main()
    for m in dlg2.descendants(control_type="Menu"):
        items = []
        for mi in m.descendants(control_type="MenuItem"):
            try:
                t = mi.window_text() or ""
                if t.strip() and t != "Hand":
                    items.append((t, mi.rectangle()))
            except Exception:
                pass
        if items:
            print(f"\nMenu in {m.window_text()!r}:")
            for t, r in items:
                print(f"  - {t!r:<60} rect={r}")

    # Also try: look for popup window
    print("\nAll top-level windows after opening menu:")
    for w in Desktop(backend="uia").windows():
        try:
            t = w.window_text() or ""
            cn = w.class_name() or ""
            if t or cn:
                print(f"  [{cn:<25}] {t!r}")
        except Exception:
            pass


if __name__ == "__main__":
    main()
