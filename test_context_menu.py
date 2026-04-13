"""
Send Shift+F10 to HRC with an Outline node selected, then enumerate the popup menu.
Pre-req: user has clicked an Outline node so it's selected.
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


def main():
    dlg = find_main()
    dlg.set_focus()
    time.sleep(0.5)

    print("Sending Shift+F10 (application-key) to open context menu...")
    send_keys("+{F10}")
    time.sleep(0.6)

    # Look for any new popup menu
    print("\nScanning for popup Menu controls across desktop:")
    for w in Desktop(backend="uia").windows():
        try:
            cn = w.class_name() or ""
            # SWT context menus usually show as a top-level window named something like "HRC Classic" or as a Menu
            for m in w.descendants(control_type="Menu"):
                items = []
                for mi in m.descendants(control_type="MenuItem"):
                    try:
                        t = mi.window_text() or ""
                        if t.strip():
                            items.append(t)
                    except Exception:
                        pass
                if items and any("lock" in it.lower() or "freq" in it.lower() or "strategy" in it.lower() for it in items):
                    print(f"\n>>> Popup Menu in window [{cn}] {w.window_text()!r}:")
                    for it in items:
                        print(f"    - {it!r}")
                    return
        except Exception as e:
            print(f"  err: {e}")

    # If nothing poker-specific found, list every Menu anywhere (first 40 items each)
    print("\nNo obvious lock menu. Listing ALL menus:")
    for w in Desktop(backend="uia").windows():
        try:
            for m in w.descendants(control_type="Menu"):
                items = []
                for mi in m.descendants(control_type="MenuItem"):
                    try:
                        t = mi.window_text() or ""
                        if t.strip():
                            items.append(t)
                    except Exception:
                        pass
                if items:
                    print(f"\n  Window [{w.class_name()}] {w.window_text()!r}  menu items:")
                    for it in items[:40]:
                        print(f"    - {it!r}")
        except Exception:
            pass


if __name__ == "__main__":
    main()
