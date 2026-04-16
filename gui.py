"""
GUI for HRC Node Locker — supports multiple lock configs in one run.
"""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext
import sys


SEATS = ["UTG", "HJ", "CO", "BU", "SB", "BB"]
FACING_OPTIONS = [
    "3B", "V3B", "4B", "V4B", "5B", "V5B",
    "CB", "VCB", "BARREL", "VBARREL",
    "DELAYED_CB", "BET_VS_MISSED", "BXB",
    "RIVER_PROBE", "RIVER_BARREL", "VRIVER_BARREL",
]
ACTIONS = ["fold", "call", "raise", "check", "bet"]


class LockRow:
    def __init__(self, parent, row_idx, on_remove):
        self.frame = ttk.Frame(parent)
        self.frame.grid(row=row_idx, column=0, sticky="ew", pady=1)

        self.seat_var = tk.StringVar(value="UTG")
        self.facing_var = tk.StringVar(value="3B")
        self.action_var = tk.StringVar(value="fold")
        self.deviation_var = tk.StringVar(value="5.0")

        ttk.Combobox(self.frame, textvariable=self.seat_var, values=SEATS,
                     state="readonly", width=5).pack(side="left", padx=2)
        ttk.Combobox(self.frame, textvariable=self.facing_var, values=FACING_OPTIONS,
                     state="readonly", width=14).pack(side="left", padx=2)
        ttk.Combobox(self.frame, textvariable=self.action_var, values=ACTIONS,
                     state="readonly", width=6).pack(side="left", padx=2)
        ttk.Entry(self.frame, textvariable=self.deviation_var, width=6).pack(side="left", padx=2)
        ttk.Label(self.frame, text="%").pack(side="left")
        ttk.Button(self.frame, text="X", width=2, command=lambda: on_remove(self)).pack(side="left", padx=(8, 0))

    def get_config(self):
        return {
            "seat": self.seat_var.get(),
            "facing": self.facing_var.get(),
            "action": self.action_var.get(),
            "deviation": float(self.deviation_var.get()),
        }

    def destroy(self):
        self.frame.destroy()

    def summary(self):
        return f"{self.seat_var.get()} {self.facing_var.get()} {self.action_var.get()} {self.deviation_var.get()}%"


class NodeLockerGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("HRC Node Locker")
        self.root.resizable(False, False)

        self.lock_rows: list[LockRow] = []
        self._running = False
        self._stop_requested = False
        self._build_ui()
        self._add_row()

    def _build_ui(self):
        main = ttk.Frame(self.root, padding=12)
        main.grid(row=0, column=0, sticky="nsew")

        # Export file
        export_frame = ttk.Frame(main)
        export_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(export_frame, text="Export:").pack(side="left")
        self.export_var = tk.StringVar(value="C:/Users/sergi/HoldemResources/SavedHands/6max.zip")
        ttk.Entry(export_frame, textvariable=self.export_var, width=50).pack(side="left", padx=4, fill="x", expand=True)
        ttk.Button(export_frame, text="...", width=3, command=self._browse_export).pack(side="right")

        # Header
        header = ttk.Frame(main)
        header.grid(row=1, column=0, sticky="ew")
        for text, w in [("Seat", 7), ("Facing", 16), ("Action", 8), ("Dev", 6)]:
            ttk.Label(header, text=text, width=w, anchor="w").pack(side="left", padx=2)

        # Lock rows container
        self.rows_frame = ttk.Frame(main)
        self.rows_frame.grid(row=2, column=0, sticky="ew")

        # Add button
        ttk.Button(main, text="+ Add Lock", command=self._add_row).grid(row=3, column=0, sticky="w", pady=4)

        # Options
        opts = ttk.Frame(main)
        opts.grid(row=4, column=0, sticky="ew", pady=4)
        self.dryrun_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opts, text="Dry run", variable=self.dryrun_var).pack(side="left", padx=(0, 12))
        self.solve_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(opts, text="Solve after", variable=self.solve_var).pack(side="left")
        ttk.Label(opts, text="  CI Target:").pack(side="left", padx=(12, 0))
        self.ci_var = tk.StringVar(value="10.0")
        ttk.Entry(opts, textvariable=self.ci_var, width=6).pack(side="left", padx=2)

        # Run button
        btn_frame = ttk.Frame(main)
        btn_frame.grid(row=5, column=0, pady=4)
        self.run_btn = ttk.Button(btn_frame, text="Run All", command=self._run)
        self.run_btn.pack(side="left", padx=4)
        self.stop_btn = ttk.Button(btn_frame, text="Stop", command=self._stop, state="disabled")
        self.stop_btn.pack(side="left", padx=4)
        ttk.Button(btn_frame, text="Reset HRC", command=self._reset_hrc).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="Clear Log", command=self._clear_log).pack(side="left", padx=4)

        # Log
        self.log = scrolledtext.ScrolledText(main, width=75, height=22, font=("Consolas", 9))
        self.log.grid(row=6, column=0, pady=(4, 0), sticky="nsew")
        self.log.configure(state="disabled")

    def _browse_export(self):
        path = filedialog.askopenfilename(
            filetypes=[("HRC Export", "*.zip"), ("All files", "*.*")],
            initialdir="C:/Users/sergi/HoldemResources/SavedHands",
        )
        if path:
            self.export_var.set(path)

    def _add_row(self):
        idx = len(self.lock_rows)
        row = LockRow(self.rows_frame, idx, self._remove_row)
        self.lock_rows.append(row)

    def _remove_row(self, row: LockRow):
        if len(self.lock_rows) <= 1:
            return
        self.lock_rows.remove(row)
        row.destroy()
        for i, r in enumerate(self.lock_rows):
            r.frame.grid(row=i)

    def _log_write(self, text: str):
        self.log.configure(state="normal")
        self.log.insert("end", text)
        self.log.see("end")
        self.log.configure(state="disabled")
        self.root.update_idletasks()

    def _clear_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def _stop(self):
        self._stop_requested = True
        self._log_write("\n*** STOP REQUESTED ***\n")

    def _reset_hrc(self):
        """Collapse all tree nodes in HRC to reset state."""
        try:
            from hrc_driver import HRC
            hrc = HRC.connect()
            tv = list(hrc._dlg.descendants(control_type="Tree"))[0]
            for r in tv.roots():
                try:
                    r.collapse()
                except Exception:
                    pass
            self._log_write("HRC tree reset (all collapsed)\n")
        except Exception as e:
            self._log_write(f"Reset failed: {e}\n")

    def _run(self):
        if self._running:
            return
        self._running = True
        self._stop_requested = False
        self.run_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self._clear_log()
        configs = [r.get_config() for r in self.lock_rows]
        summaries = [r.summary() for r in self.lock_rows]
        self.root.iconify()
        thread = threading.Thread(target=self._run_worker, args=(configs, summaries), daemon=True)
        thread.start()

    def _run_worker(self, configs, summaries):
        try:
            self._run_impl(configs, summaries)
        except Exception as e:
            self._log_write(f"\nERROR: {e}\n")
            import traceback
            self._log_write(traceback.format_exc())
        finally:
            self.root.after(0, self._run_done)

    def _run_done(self):
        self._running = False
        self._stop_requested = False
        self.run_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.root.deiconify()
        self.root.lift()

    def _run_impl(self, configs, summaries):
        import time

        class LogWriter:
            def __init__(self, gui):
                self.gui = gui
            def write(self, s):
                if s:
                    self.gui.root.after(0, self.gui._log_write, s)
            def flush(self):
                pass

        old_stdout = sys.stdout
        sys.stdout = LogWriter(self)

        try:
            from hrc_driver import HRC
            from export_parser import ExportTree
            from nodelocker import (
                make_predicate, _find_cbet_targets_from_export,
                navigate_to_target, navigate_postflop, apply_lock,
                lock_intermediate_ranges, _get_tv, _action_dialog_row,
                _mark_node_touched,
                ACTION_NAMES, FACING_TO_PRIOR_RAISES,
            )
            from postflop_nav import SCENARIOS

            export = self.export_var.get()
            dry_run = self.dryrun_var.get()
            solve = self.solve_var.get()

            tree = ExportTree(export)
            hrc = HRC.connect()
            tv = _get_tv(hrc)

            total_succeeded = 0
            touched_nodes = set()

            for ci, (cfg, summary) in enumerate(zip(configs, summaries)):
                if self._stop_requested:
                    print("\nStopped by user.")
                    break
                seat = cfg["seat"]
                facing = cfg["facing"]
                action = cfg["action"]
                deviation = cfg["deviation"]
                is_postflop = facing in SCENARIOS

                print(f"\n{'#'*60}")
                print(f"Config {ci+1}/{len(configs)}: {summary}")
                print(f"{'#'*60}\n")

                if is_postflop:
                    entries = _find_cbet_targets_from_export(tree, seat)
                    scenario = SCENARIOS[facing]
                    print(f"Found {len(entries)} preflop lines where {seat} calls to flop")
                    print(f"Scenario: {scenario.description}\n")

                    if not entries:
                        print("No targets found.\n")
                        continue

                    if not dry_run:
                        lock_intermediate_ranges(hrc, tv, entries, touched_nodes)

                    succeeded = 0
                    failed = 0

                    for ti, t in enumerate(entries):
                        if self._stop_requested:
                            break
                        steps_str = " > ".join(f"{s.seat}-{s.letter}" for s in t.nav_steps)
                        print(f"[{ti+1}/{len(entries)}] node={t.nid}  nav=[{steps_str}]")

                        lr = {"s": 0, "f": 0, "n": 0}

                        def _on_target(item, freq, resp_letter):
                            lr["n"] += 1
                            if freq is None:
                                print(f"  {seat}-{resp_letter}: OCR_FAIL")
                                lr["f"] += 1
                                return
                            dialog_row = _action_dialog_row(action)
                            new_pct = min(100.0, max(0.0, freq + deviation))
                            print(f"  {seat}-{resp_letter}: {action} {freq:.1f}% -> {new_pct:.1f}%")
                            if dry_run:
                                print(f"  DRY RUN")
                                lr["s"] += 1
                            else:
                                if apply_lock(hrc, tv, dialog_row, new_pct):
                                    print(f"  LOCKED")
                                    _mark_node_touched(touched_nodes, t.nav_steps, seat)
                                    lr["s"] += 1
                                else:
                                    lr["f"] += 1

                        navigate_postflop(hrc, tv, t, seat, facing, action,
                                          on_target=_on_target)
                        if lr["n"] == 0:
                            print("  No matching spots")
                            failed += 1
                        else:
                            succeeded += lr["s"]
                            failed += lr["f"]

                    print(f"\nResult: {succeeded} locked, {failed} failed")
                    total_succeeded += succeeded

                else:
                    predicate = make_predicate(seat, facing)
                    targets = tree.find_targets(predicate)
                    print(f"Found {len(targets)} {seat} facing {facing} nodes\n")

                    if not targets:
                        print("No targets found.\n")
                        continue

                    if not dry_run:
                        lock_intermediate_ranges(hrc, tv, targets, touched_nodes)

                    succeeded = 0
                    failed = 0

                    for ti, t in enumerate(targets):
                        if self._stop_requested:
                            break
                        steps_str = " > ".join(f"{s.seat}-{s.letter}" for s in t.nav_steps)
                        print(f"[{ti+1}/{len(targets)}] node={t.nid}  nav=[{steps_str}]")

                        ok = navigate_to_target(hrc, tv, t)
                        if not ok:
                            failed += 1
                            continue

                        rng = hrc.read_range()
                        if not rng or not rng.actions:
                            print("  FAIL: no range data")
                            failed += 1
                            continue

                        abs_freqs = [(a.action, a.freq) for a in rng.actions]
                        total = sum(f for _, f in abs_freqs)
                        if total == 0:
                            print("  FAIL: zero total freq")
                            failed += 1
                            continue

                        dialog_row = _action_dialog_row(action)
                        target_action_name = ACTION_NAMES.get(action, action)
                        rng_idx = next((i for i, a in enumerate(rng.actions)
                                        if a.action == target_action_name), None)
                        current_rel = abs_freqs[rng_idx][1] / total * 100 if rng_idx is not None else 0.0
                        new_pct = min(100.0, max(0.0, current_rel + deviation))
                        print(f"  {action}: {current_rel:.1f}% -> {new_pct:.1f}%")

                        node_key = tuple((s.seat, s.letter) for s in t.nav_steps)
                        if node_key in touched_nodes:
                            print(f"  SKIP: already locked")
                            continue

                        if dry_run:
                            print(f"  DRY RUN")
                            succeeded += 1
                        else:
                            if apply_lock(hrc, tv, dialog_row, new_pct):
                                print(f"  LOCKED {action}={new_pct:.1f}%")
                                _mark_node_touched(touched_nodes, t.nav_steps, seat)
                                succeeded += 1
                            else:
                                failed += 1

                    print(f"\nResult: {succeeded} locked, {failed} failed")
                    total_succeeded += succeeded

            print(f"\n{'='*60}")
            print(f"ALL DONE: {total_succeeded} total locks applied across {len(configs)} configs")

            if solve and not dry_run and total_succeeded > 0:
                print("\nRunning Nash solve...")
                ci = float(self.ci_var.get())
                ok = hrc.run_nash_and_wait(timeout=600, ci_target=ci)
                print("Solve complete" if ok else "Solve timed out")

        finally:
            sys.stdout = old_stdout

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    NodeLockerGUI().run()
