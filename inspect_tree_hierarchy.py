"""
Build the actual UIA parent-child hierarchy of TreeItems.
Then we can DFS-enumerate them in the tree's own order.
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
    tree_items = list(dlg.descendants(control_type="TreeItem"))
    print(f"Total TreeItems: {len(tree_items)}\n")

    # Group each item under its parent TreeItem (or 'ROOT' for top-level ones)
    parents = {}
    for it in tree_items:
        try:
            p = it.parent()
            # Walk up to find the TreeItem parent
            up = p
            found = None
            depth = 0
            while up and depth < 10:
                try:
                    if up.element_info.control_type == "TreeItem":
                        found = up
                        break
                    up = up.parent()
                    depth += 1
                except Exception:
                    break
            parents[it] = found
        except Exception:
            parents[it] = None

    roots = [it for it in tree_items if parents[it] is None]
    print(f"Root TreeItems (no TreeItem parent): {len(roots)}")

    # Print tree
    def text_of(it):
        try:
            return (it.window_text() or "").strip()
        except Exception:
            return "?"

    # Build children map
    children = {it: [] for it in tree_items}
    children[None] = []
    for it, p in parents.items():
        children.setdefault(p, []).append(it)

    def print_tree(node, depth, idx_path):
        t = text_of(node)
        try:
            r = node.rectangle()
        except Exception:
            r = None
        print(f"  {'  '*depth}[{'/'.join(str(i) for i in idx_path)}] {t!r}  rect={r}")
        for i, c in enumerate(children.get(node, [])):
            print_tree(c, depth + 1, idx_path + [i])

    print("\nTree structure:")
    for i, root in enumerate(roots):
        print_tree(root, 0, [i])


if __name__ == "__main__":
    main()
