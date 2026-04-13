"""
Inspect the Outline pane specifically for UIA TreeItem children.
The Outline pane is the game-tree navigator (left-ish side), rect approximately (895, 785)-(1667, 1039).
"""
import sys, io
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

    # Find the "Outline" TabControl and its content pane
    outline_tab = None
    for t in dlg.descendants(control_type="Tab"):
        try:
            if (t.window_text() or "").strip() == "Outline":
                outline_tab = t
                break
        except Exception:
            continue

    if outline_tab:
        r = outline_tab.rectangle()
        print(f"Outline TabControl rect: {r}\n")
    else:
        print("Outline Tab not found by name; falling back to all TreeItems with rect dump\n")

    # Print every TreeItem anywhere, with rect + text
    tree_items = []
    for c in dlg.descendants(control_type="TreeItem"):
        try:
            tree_items.append((c.rectangle(), (c.window_text() or "").strip(), c))
        except Exception:
            pass

    print(f"Total TreeItems in HRC window: {len(tree_items)}\n")

    # Group by rough y-band buckets of 200px to see where they cluster
    from collections import Counter
    buckets = Counter()
    for r, t, _ in tree_items:
        buckets[r.top // 200] += 1
    print("TreeItem y-distribution (bucket of 200px):")
    for b in sorted(buckets):
        print(f"  y in [{b*200}-{(b+1)*200}): {buckets[b]} items")

    # Print all items sorted by y
    tree_items.sort(key=lambda x: (x[0].top, x[0].left))
    print("\nAll TreeItems:")
    for r, t, _ in tree_items:
        print(f"  y={r.top:<5} x={r.left:<5} h={r.bottom-r.top:<3} text={t!r}")


if __name__ == "__main__":
    main()
