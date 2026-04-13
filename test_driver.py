"""
Clean validation: lock folds at GTO+5, solve, verify folds went to target.
Pre-req: HRC open, Outline node selected (no prior locks).
"""
import sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from hrc_driver import HRC


def main():
    hrc = HRC.connect()

    before = hrc.read_range()
    if not before:
        print("Could not read current range")
        return
    print(f"BEFORE: {before.raw!r}")
    print(f"  position={before.position}")
    for i, a in enumerate(before.actions):
        print(f"  row {i}: {a.action}{' '+a.size if a.size else ''} = {a.freq}%")

    # Lock the first action (top row) at its current value + 5
    target_action = before.actions[0]
    target_pct = min(100.0, target_action.freq + 5.0)
    print(f"\nTarget: row 0 ({target_action.action}) → {target_pct:.2f}% (was {target_action.freq}%)")

    print("\nOpening freq lock dialog ...")
    if not hrc.open_freq_lock_dialog():
        print("Failed to open freq lock dialog")
        return

    print("Applying lock ...")
    hrc.apply_freq_lock({0: target_pct})
    time.sleep(1.0)

    print("Running Nash (this may take 30-120s) ...")
    ok = hrc.run_nash_and_wait(timeout=300)
    print(f"Nash complete: {ok}")

    after = hrc.read_range()
    print(f"\nAFTER: {after.raw!r}")
    if after:
        for i, a in enumerate(after.actions):
            mark = " <-- LOCKED" if i == 0 else ""
            print(f"  row {i}: {a.action}{' '+a.size if a.size else ''} = {a.freq}%{mark}")

        delta = abs(after.actions[0].freq - target_pct)
        print(f"\nTarget {target_pct:.2f}% vs actual row-0 {after.actions[0].freq:.2f}%  (delta {delta:.2f}%)")
        if delta < 2.0:
            print("*** Row 0 targeting CORRECT ***")
        else:
            # Check if another row hit the target
            for i, a in enumerate(after.actions):
                if abs(a.freq - target_pct) < 2.0:
                    print(f"!! Row {i} ({a.action}) was hit instead. Row targeting off.")
                    break
            else:
                print("!! No row hit target — solve may not have honored lock")


if __name__ == "__main__":
    main()
