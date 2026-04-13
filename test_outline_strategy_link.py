"""
Verify that Outline navigation updates the Strategy Table's action-code tree.
If yes, we can use Strategy Table content as the betting line for the current Outline node.
"""
import sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto.keyboard import send_keys
from hrc_driver import HRC


def read_strategy_action_tree(hrc):
    """Return the list of TreeItems in the Strategy Table as (top, left, text)."""
    rows = []
    for c in hrc._dlg.descendants(control_type="TreeItem"):
        try:
            r = c.rectangle()
            t = (c.window_text() or "").strip()
        except Exception:
            continue
        if 580 < r.top < 1040 and 810 < r.left < 1475:
            rows.append((r.top, r.left, t))
    rows.sort()
    return rows


def tree_summary(rows):
    """Compact string like: 'R(d0) C(d1) 3B(d1) ...'"""
    return " ".join(f"{t}(d{(l - 860) // 20})" for (_, l, t) in rows)


def main():
    hrc = HRC.connect()
    hrc.focus_main(settle=0.5)

    # Go to top of Outline tree
    send_keys("{HOME}")
    time.sleep(0.4)

    print("Walking Outline with Down arrows; reading Range + Strategy Table at each.\n")
    prev_range = None
    prev_tree = None
    for i in range(20):
        rng = hrc.read_range()
        tree = read_strategy_action_tree(hrc)
        tree_sig = tree_summary(tree)

        if rng:
            pos = rng.position or "?"
            freqs = ", ".join(f"{a.action}={a.freq}%" for a in rng.actions)
        else:
            pos = "?"
            freqs = ""

        changed = (rng.raw if rng else "") != prev_range or tree_sig != prev_tree
        marker = "*" if changed else " "
        print(f"{marker} [{i:>2}] pos={pos:<3}  tree=[{tree_sig}]")
        if rng:
            print(f"       range: {freqs}")

        prev_range = rng.raw if rng else ""
        prev_tree = tree_sig

        send_keys("{DOWN}")
        time.sleep(0.35)


if __name__ == "__main__":
    main()
