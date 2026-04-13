"""What do the rootless TreeItems look like and what are their children?"""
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


def main():
    dlg = find_main()
    items = list(dlg.descendants(control_type="TreeItem"))
    print(f"{len(items)} TreeItems")

    # Rootless: no TreeItem in parent chain
    rootless = []
    for it in items:
        try:
            p = it.parent()
            up_depth = 0
            rootless_ok = True
            while p and up_depth < 15:
                if p.element_info.control_type == "TreeItem":
                    rootless_ok = False
                    break
                p = p.parent()
                up_depth += 1
            if rootless_ok:
                rootless.append(it)
        except Exception:
            pass

    print(f"Rootless: {len(rootless)}\n")
    for i, r in enumerate(rootless):
        try:
            text = (r.window_text() or "").strip()
            rect = r.rectangle()
            state = r.element_info.element.CurrentExpandCollapseState
        except Exception as e:
            state = f"err:{e}"
            text = "?"
            rect = "?"
        print(f"[{i}] text={text!r} rect={rect} state={state}")
        # Get children
        try:
            kids = [c for c in r.children() if c.element_info.control_type == "TreeItem"]
        except Exception:
            kids = []
        print(f"    {len(kids)} children:")
        for j, k in enumerate(kids[:10]):
            try:
                print(f"      [{j}] {(k.window_text() or '').strip()!r}")
            except Exception:
                pass


if __name__ == "__main__":
    main()
