"""
Walk the Outline tree exhaustively via keyboard. At each stop record:
  - Range pane text (position + actions)
  - Strategy Table's action-code tree (as a proxy for betting line)

Strategy: go to Home, expand all (try Right each step), then Down until state stops changing.
Pre-req: HRC open, Outline tab focused (or main HRC has focus so Home goes to Outline).
"""
import sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto.keyboard import send_keys
from hrc_driver import HRC


def read_st_tree(hrc):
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


def st_signature(rows):
    return " ".join(f"{t}(x{l})" for (_, l, t) in rows)


def main():
    hrc = HRC.connect()
    hrc.focus_main(settle=0.6)

    # Jump to root
    send_keys("{HOME}")
    time.sleep(0.4)

    # First expand all by pressing * (standard Windows tree: expand all children of current)
    # Then walk Down until range + ST signature stop advancing.
    send_keys("*")  # expand subtree (standard tree keybinding)
    time.sleep(1.5)

    send_keys("{HOME}")
    time.sleep(0.4)

    visited = []
    stale = 0
    max_steps = 200
    prev_key = None
    for i in range(max_steps):
        rng = hrc.read_range()
        st = read_st_tree(hrc)
        key = (rng.raw if rng else "", st_signature(st))
        if key == prev_key:
            stale += 1
            if stale > 3:
                print(f"\nReached end after {i} steps (repeat state).")
                break
        else:
            stale = 0
            prev_key = key
            visited.append((i, rng, st))
            pos = rng.position if rng else "?"
            actions = "; ".join(f"{a.action}{(' '+a.size) if a.size else ''}={a.freq}%" for a in rng.actions) if rng else ""
            st_sig = st_signature(st)
            print(f"[{i:>3}] pos={pos:<3}  st=[{st_sig}]")
            print(f"      actions: {actions}")
        send_keys("{DOWN}")
        time.sleep(0.28)

    print(f"\nTotal unique states visited: {len(visited)}")


if __name__ == "__main__":
    main()
