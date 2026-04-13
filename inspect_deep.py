"""
Deeper UIA inspection: find the game tree pane and see if it exposes children.
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pywinauto import Application, Desktop

def main():
    candidates = [
        w for w in Desktop(backend="uia").windows()
        if w.class_name() == "SWT_Window0" and "HRC" in (w.window_text() or "")
    ]
    if not candidates:
        print("HRC not found")
        return
    win = candidates[0]
    app = Application(backend="uia").connect(handle=win.handle)
    dlg = app.window(handle=win.handle)

    # Full dump to file with bigger depth
    dlg.print_control_identifiers(depth=14, filename="hrc_deep.txt")
    with open("hrc_deep.txt", "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    print(f"Deep dump bytes: {len(text)}")
    print(f"Lines: {len(text.splitlines())}")

    # Count control types to understand structure
    from collections import Counter
    import re
    types = Counter(re.findall(r"^\s*\|?\s*(\w+) -", text, re.MULTILINE))
    print("\nControl type counts:")
    for t, c in types.most_common():
        print(f"  {t}: {c}")

    # Look for anything that has poker-relevant text
    keywords = ["tree", "node", "range", "hand", "strategy", "lock", "frequency",
                "BB", "SB", "BU", "CO", "UTG", "HJ", "fold", "call", "raise",
                "BTN", "MP", "EP"]
    print("\nLines containing interesting keywords:")
    for line in text.splitlines():
        low = line.lower()
        if any(k.lower() in low for k in keywords):
            print("  " + line.strip()[:200])

if __name__ == "__main__":
    main()
