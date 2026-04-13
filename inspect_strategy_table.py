"""
Inspect the Strategy Table tab: click it, then dump what it shows.
We want to see if it enumerates decisions in a flat, parseable way.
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
    # Click the "Strategy Table" TabItem
    for ti in dlg.descendants(control_type="TabItem"):
        try:
            t = ti.window_text() or ""
            if t == "Strategy Table":
                print(f"Clicking Strategy Table tab at {ti.rectangle()}")
                ti.click_input()
                time.sleep(1.0)
                break
        except Exception:
            continue

    # Dump the hand-tab pane's descendants: look for Table, Text, Edit with line info
    print("\n=== Descendants under Hand tab ===\n")
    hand_tab = None
    for d in dlg.descendants(control_type="Pane"):
        try:
            t = d.window_text() or ""
            if t.endswith(".hrcz"):
                hand_tab = d
                break
        except Exception:
            continue

    target = hand_tab if hand_tab else dlg
    interesting_types = ("Table", "DataItem", "TreeItem", "ListItem", "Edit", "Text", "HeaderItem", "Header", "Custom", "Group")
    for c in target.descendants():
        try:
            ct = c.element_info.control_type or "?"
            t = (c.window_text() or "")[:100]
            r = c.rectangle()
            aid = c.element_info.automation_id or ""
            cn = c.class_name() or ""
            if ct in interesting_types and (t.strip() or cn in ("SWT_Window0", "Edit")):
                print(f"  [{ct:<12}] cn={cn:<18} aid={aid:<10} rect={r}  text={t!r}")
        except Exception:
            pass


if __name__ == "__main__":
    main()
