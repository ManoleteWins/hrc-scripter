"""
DFS walker: at each step try Right (expand/enter child), then Down.
Continue until we've traversed everything.
"""
import sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto.keyboard import send_keys
from hrc_driver import HRC


def main():
    hrc = HRC.connect()
    hrc.focus_main(settle=0.6)

    send_keys("{HOME}")
    time.sleep(0.4)

    visited = []
    seen = set()
    prev = None

    def record():
        rng = hrc.read_range()
        key = rng.raw if rng else "(no range)"
        if key not in seen:
            seen.add(key)
            visited.append(rng)
            pos = rng.position if rng else "?"
            actions = "; ".join(f"{a.action}{(' '+a.size) if a.size else ''}={a.freq}%" for a in rng.actions) if rng else ""
            print(f"[{len(visited):>3}] pos={pos:<3}  {actions}")
        return key

    record()

    # Strategy: at each state, first try Right (expand or enter), then Down.
    # Repeat until many steps with no new node seen.
    stale = 0
    for step in range(500):
        send_keys("{RIGHT}")
        time.sleep(0.15)
        send_keys("{DOWN}")
        time.sleep(0.22)
        cur = record()
        if cur == prev:
            stale += 1
            if stale > 15:
                print(f"\nEnd after {step} steps (no progress)")
                break
        else:
            stale = 0
            prev = cur

    print(f"\nTotal unique nodes visited: {len(visited)}")


if __name__ == "__main__":
    main()
