"""
Parse a full-tree HRC export. Build a tree model and identify 'facing 3b' nodes.
"""
import sys, io, json, zipfile, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")


def load_export(zip_path):
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        settings = json.loads(z.read("settings.json"))
        nodes = {}
        for n in names:
            if n.startswith("nodes/") and n.endswith(".json"):
                idx = int(os.path.basename(n).split(".")[0])
                nodes[idx] = json.loads(z.read(n))
    return settings, nodes


def is_raise(t): return t == "R"
def is_fold(t): return t == "F"


def count_raises_in_sequence(seq):
    """Number of R actions in the preflop action sequence."""
    return sum(1 for a in seq if a.get("type") == "R" and a.get("street") == 0)


def aggregate_action_freqs(node):
    """Weighted played[] aggregated across all combos."""
    totals = [0.0] * len(node["actions"])
    total_w = 0.0
    for combo, d in node["hands"].items():
        w = d["weight"]
        total_w += w
        for i, p in enumerate(d["played"]):
            totals[i] += w * p
    if total_w == 0:
        return [0.0] * len(node["actions"])
    return [t / total_w * 100.0 for t in totals]


def describe_sequence(seq):
    parts = []
    for a in seq:
        p = a.get("player")
        t = a.get("type")
        amt = a.get("amount", 0)
        if t == "R":
            parts.append(f"P{p}:R{amt}")
        else:
            parts.append(f"P{p}:{t}")
    return " → ".join(parts) if parts else "(root)"


def main():
    settings, nodes = load_export("C:/Users/sergi/HoldemResources/SavedHands/Hand_locked_test.zip")
    print(f"Loaded {len(nodes)} nodes.")
    stacks = settings["handdata"]["stacks"]
    blinds = settings["handdata"]["blinds"]
    print(f"Stacks: {stacks}  Blinds: {blinds}  (n_players={len(stacks)})\n")

    # For each node: show line, acting player, fold freq, whether facing 3b
    header = f"{'id':>3} {'player':>6} {'prior_raises':>12} {'facing_3b':>9} {'fold%':>6}  line"
    print(header); print("-" * 100)
    facing_3b_nodes = []
    for nid in sorted(nodes):
        n = nodes[nid]
        if n.get("street") != 0:
            continue  # preflop only for now
        seq = n.get("sequence", [])
        prior_raises = count_raises_in_sequence(seq)
        facing_3b = prior_raises >= 2  # open + 3b = 2 raises
        freqs = aggregate_action_freqs(n)
        # fold is always first action per convention
        fold_pct = freqs[0] if n["actions"][0]["type"] == "F" else 0.0
        actor = n.get("player")
        print(f"{nid:>3} {actor:>6} {prior_raises:>12} {str(facing_3b):>9} {fold_pct:>6.2f}  {describe_sequence(seq)}")
        if facing_3b:
            facing_3b_nodes.append((nid, actor, fold_pct, seq))

    print(f"\nFacing-3b nodes: {len(facing_3b_nodes)}")
    for nid, actor, fold_pct, seq in facing_3b_nodes:
        print(f"  node {nid}: player {actor} facing 3b, current fold% = {fold_pct:.2f}")


if __name__ == "__main__":
    main()
