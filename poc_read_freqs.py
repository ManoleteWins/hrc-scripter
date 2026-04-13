"""
POC: connect to running HRC and read the current node's action frequencies
from the Range pane's Edit field. Parse into {action: freq_pct}.
"""
import sys, io, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop

FREQ_PATTERN = re.compile(
    r"(?P<action>folds|checks|calls|raises|bets|all-in|all in|shoves)"
    r"(?:\s+(?P<size>[\d\.]+(?:bb|x|%|BB)?))?"
    r"\s*\((?P<freq>[\d\.]+)%\)",
    re.IGNORECASE,
)


def find_hrc_window():
    for w in Desktop(backend="uia").windows():
        if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or ""):
            return w
    return None


def find_range_edit(dlg):
    """
    Find the Edit control whose text summarises the current node's strategy.
    Heuristic: within the Range pane, it's the Edit whose text matches
    a player-label pattern like 'BB: folds (x%) checks (y%) raises ...'.
    """
    for edit in dlg.descendants(control_type="Edit"):
        try:
            txt = edit.window_text() or ""
        except Exception:
            continue
        if "%" in txt and FREQ_PATTERN.search(txt):
            return edit, txt
    return None, None


def parse_freqs(text):
    out = []
    for m in FREQ_PATTERN.finditer(text):
        out.append({
            "action": m.group("action").lower(),
            "size": m.group("size"),
            "freq": float(m.group("freq")),
        })
    # Also try to pull the leading position label, e.g. "BB:" or "BU:"
    label = re.match(r"\s*([A-Za-z0-9+]+)\s*:", text)
    position = label.group(1) if label else None
    return position, out


def main():
    win = find_hrc_window()
    if not win:
        print("HRC window not found. Open HRC first.")
        return
    app = Application(backend="uia").connect(handle=win.handle)
    dlg = app.window(handle=win.handle)

    edit, raw = find_range_edit(dlg)
    if not edit:
        print("Could not find a Range Edit field with frequency text.")
        print("Is a hand loaded, and is the Range view visible?")
        return

    print(f"Raw text: {raw!r}\n")
    position, freqs = parse_freqs(raw)
    print(f"Position: {position}")
    print(f"{'action':<10}{'size':<10}{'freq%':>8}")
    print("-" * 28)
    for f in freqs:
        size = f["size"] or ""
        print(f"{f['action']:<10}{size:<10}{f['freq']:>7.2f}")
    total = sum(f["freq"] for f in freqs)
    print(f"{'TOTAL':<10}{'':<10}{total:>7.2f}")


if __name__ == "__main__":
    main()
