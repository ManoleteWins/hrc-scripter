"""
End-to-end real solve test:
 1. Alt+R to open Nash config dialog
 2. Deep-dump its structure (to find Reset Regret checkbox and CI input)
 3. Try to check Reset Regret, then click OK to start solve
 4. Poll for completion: track progress dialog appearing/disappearing
 5. Once done, read Range to verify folds ≈ 78.2%

Assumes: freq lock on folds=78.2 already applied and committed (OK'd) on SB node.
"""
import sys, io, time, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop
from pywinauto.keyboard import send_keys


FREQ_PATTERN = re.compile(
    r"(?P<action>folds|checks|calls|raises|bets)"
    r"(?:\s+[\d\.]+(?:bb|x|%))?"
    r"\s*\((?P<freq>[\d\.]+)%\)",
    re.IGNORECASE,
)


def find_main():
    win = next(
        (w for w in Desktop(backend="uia").windows()
         if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or "")),
        None,
    )
    app = Application(backend="uia").connect(handle=win.handle)
    return app.window(handle=win.handle)


def find_range_text():
    main = find_main()
    for e in main.descendants(control_type="Edit"):
        try:
            txt = e.window_text() or ""
            if "%" in txt and FREQ_PATTERN.search(txt):
                return txt
        except Exception:
            continue
    return None


def dump_dialog(dlg, label):
    print(f"\n=== {label} ===")
    for c in dlg.descendants():
        try:
            ct = c.element_info.control_type or "?"
            t = c.window_text() or ""
            r = c.rectangle()
            aid = c.element_info.automation_id or ""
            cn = c.class_name() or ""
            if ct in ("Edit", "Button", "CheckBox", "ComboBox", "Text", "Spinner", "Slider", "RadioButton"):
                print(f"  [{ct:<12}] aid={aid:<10} rect={r}  text={t[:60]!r}")
        except Exception:
            pass


def find_dialog_with_button(button_title, not_title="Configure target frequencies"):
    """Find the child window containing a specific button, excluding freq-lock dialog."""
    main = find_main()
    for d in main.descendants(control_type="Window"):
        texts = [t.window_text() or "" for t in d.descendants(control_type="Text")]
        if any(not_title in x for x in texts):
            continue
        buttons = [b.window_text() or "" for b in d.descendants(control_type="Button")]
        if button_title in buttons:
            return d
    return None


def main():
    main = find_main()
    main.set_focus()
    time.sleep(0.4)

    print("Sending Alt+R to open Nash config")
    send_keys("%r")
    time.sleep(1.5)

    nash = find_dialog_with_button("OK")
    if not nash:
        print("Nash dialog not found")
        return

    print(f"Nash dialog rect: {nash.rectangle()}")
    dump_dialog(nash, "Nash config dialog controls")

    # Try to tick any checkbox that mentions Reset/Regret
    print("\nChecking all checkboxes in Nash dialog:")
    for cb in nash.descendants(control_type="CheckBox"):
        try:
            print(f"  CheckBox: {cb.window_text()!r}, toggle_state={cb.get_toggle_state()}")
        except Exception:
            pass

    # Read initial Range (before solve)
    before = find_range_text()
    print(f"\nRange BEFORE solve: {before!r}")

    # Click OK to start
    print("\nClicking Nash OK to start solve...")
    ok_btn = None
    for b in nash.descendants(control_type="Button"):
        if b.window_text() == "OK":
            ok_btn = b; break
    if not ok_btn:
        print("OK button not found, aborting")
        return
    ok_btn.click_input()

    # Poll. Look for: (a) a progress dialog appearing with a Stop/Cancel button,
    # and (b) for it to close again. Also watch for Range text change.
    print("\nPolling... (max 180s)\n")
    start = time.time()
    last_range = before
    last_status = ""
    solve_started = False
    solve_ended = False
    while time.time() - start < 180:
        elapsed = time.time() - start
        main2 = find_main()
        # Check for any top-level sub-dialogs
        dialog_buttons = set()
        dialog_title_text = ""
        for d in main2.descendants(control_type="Window"):
            btns = [b.window_text() or "" for b in d.descendants(control_type="Button")]
            if any(x in btns for x in ("Stop", "Cancel", "Abort", "Pause")):
                dialog_buttons.update(btns)
                tags = [t.window_text() or "" for t in d.descendants(control_type="Text") if (t.window_text() or "").strip()]
                dialog_title_text = " | ".join(tags[:4])

        # Status bar text
        status_txt = ""
        for s in main2.descendants(control_type="StatusBar"):
            for sub in s.descendants(control_type="Text"):
                st = sub.window_text() or ""
                if st.strip():
                    status_txt = st
                    break
            if status_txt:
                break

        rtext = find_range_text() or ""

        if dialog_buttons and not solve_started:
            solve_started = True
            print(f"[{elapsed:5.1f}s] Progress dialog appeared. Buttons: {dialog_buttons}. Texts: {dialog_title_text!r}")
        if solve_started and not dialog_buttons and not solve_ended:
            solve_ended = True
            print(f"[{elapsed:5.1f}s] Progress dialog closed. Solve complete.")
            break

        if status_txt != last_status:
            print(f"[{elapsed:5.1f}s] StatusBar: {status_txt[:120]!r}")
            last_status = status_txt
        if rtext != last_range:
            print(f"[{elapsed:5.1f}s] Range updated: {rtext!r}")
            last_range = rtext

        time.sleep(2.0)

    after = find_range_text()
    print(f"\nRange AFTER solve: {after!r}")


if __name__ == "__main__":
    main()
