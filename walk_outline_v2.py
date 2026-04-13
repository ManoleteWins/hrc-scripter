"""
Walker v2: expand-all via numpad star, then Down through everything.
"""
import sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto.keyboard import send_keys
from hrc_driver import HRC


def main():
    hrc = HRC.connect()
    hrc.focus_main(settle=0.6)

    print("Home → root")
    send_keys("{HOME}")
    time.sleep(0.4)
    print("Sending numpad * (expand all descendants)")
    send_keys("{MULTIPLY}")
    time.sleep(2.5)  # expansion may be slow for large trees

    # Back to top
    send_keys("{HOME}")
    time.sleep(0.4)

    print("\nWalking with Down ...")
    visited = []
    stale = 0
    prev_key = None
    max_steps = 400
    for i in range(max_steps):
        rng = hrc.read_range()
        key = rng.raw if rng else ""
        if key == prev_key:
            stale += 1
            if stale > 5:
                print(f"\nEnd after {i} steps (state repeated)")
                break
        else:
            stale = 0
            prev_key = key
            visited.append((i, rng))
            pos = rng.position if rng else "?"
            actions = "; ".join(f"{a.action}{(' '+a.size) if a.size else ''}={a.freq}%" for a in rng.actions) if rng else ""
            print(f"[{i:>3}] pos={pos:<3}  {actions}")
        send_keys("{DOWN}")
        time.sleep(0.25)

    print(f"\nUnique states: {len(visited)}")


if __name__ == "__main__":
    main()
