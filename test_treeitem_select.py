"""
Test: can we navigate the Outline by calling .select() or similar on a UIA TreeItem?
"""
import sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop
from hrc_driver import HRC


def main():
    hrc = HRC.connect()
    items = [c for c in hrc._dlg.descendants(control_type="TreeItem")]
    print(f"{len(items)} TreeItems total\n")

    # Read initial range
    initial = hrc.read_range()
    print(f"Initial range: {initial.raw if initial else '(none)'}\n")

    # Try selecting each item, read range after each, report what methods work
    for i, it in enumerate(items[:20]):
        try:
            text = (it.window_text() or "").strip()
            rect = it.rectangle()
        except Exception:
            continue
        method_results = {}
        for method in ("select", "invoke", "click"):
            try:
                getattr(it, method)()
                time.sleep(0.25)
                r = hrc.read_range()
                method_results[method] = r.raw if r else None
                break  # if one worked, stop
            except Exception as e:
                method_results[method] = f"ERR: {type(e).__name__}"
        print(f"[{i:>2}] text={text!r:<6} rect={rect}  result={method_results}")


if __name__ == "__main__":
    main()
