"""
Expand every TreeItem in HRC by calling UIA ExpandCollapse.expand() iteratively
until no new items appear. Then dump the final count.
"""
import sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", write_through=True)

from pywinauto import Application, Desktop


def find_main():
    win = next(
        (w for w in Desktop(backend="uia").windows()
         if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or "")),
        None,
    )
    app = Application(backend="uia").connect(handle=win.handle)
    return app.window(handle=win.handle)


def expand_all(dlg, max_iter=20):
    prev_count = -1
    for it_round in range(max_iter):
        items = list(dlg.descendants(control_type="TreeItem"))
        count = len(items)
        print(f"Round {it_round}: {count} TreeItems visible")
        if count == prev_count:
            print("No new items; stopping.")
            break
        prev_count = count

        expanded_this_round = 0
        for item in items:
            try:
                # ExpandCollapse pattern
                state = item.element_info.element.CurrentExpandCollapseState
                # 0 = Collapsed, 1 = Expanded, 2 = PartiallyExpanded, 3 = LeafNode
                if state == 0:
                    item.expand()
                    expanded_this_round += 1
            except Exception:
                try:
                    item.expand()
                    expanded_this_round += 1
                except Exception:
                    pass
        print(f"  expanded {expanded_this_round} items")
        time.sleep(0.8)  # let UI catch up


def main():
    dlg = find_main()
    expand_all(dlg)
    final = list(dlg.descendants(control_type="TreeItem"))
    print(f"\nFinal TreeItem count: {len(final)}")

    # Text histogram
    from collections import Counter
    c = Counter((it.window_text() or "").strip() for it in final)
    print(f"Action type counts: {dict(c)}")


if __name__ == "__main__":
    main()
