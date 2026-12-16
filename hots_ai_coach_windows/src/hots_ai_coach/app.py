
import csv
import hashlib
import json
import os
import queue
import threading
import tkinter as tk

from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .replay import analyze_replay


class CoachApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("HOTS AI Coach")
        self.geometry("760x520")
        self.minsize(650, 450)

        self.folder_path = tk.StringVar()
        self.status = tk.StringVar(
            value="Select a folder containing replay files."
        )

        self._messages = queue.Queue()
        self._build()

        self.after(100, self._process_messages)

    def _build(self):
        outer = ttk.Frame(self, padding=20)
        outer.pack(fill="both", expand=True)

        ttk.Label(
            outer,
            text="HOTS AI Coach",
            font=("Segoe UI", 20, "bold")
        ).pack(anchor="w")

        ttk.Label(
            outer,
            text="Batch replay collection · All players · Match summaries"
        ).pack(anchor="w", pady=(2, 20))

        ttk.Label(
            outer,
            text="Replay folder"
        ).pack(anchor="w")

        row = ttk.Frame(outer)
        row.pack(fill="x", pady=(5, 15))

        ttk.Entry(
            row,
            textvariable=self.folder_path
        ).pack(side="left", fill="x", expand=True)

        ttk.Button(
            row,
            text="Browse...",
            command=self.browse
        ).pack(side="left", padx=(8, 0))

        ttk.Label(
            outer,
            text=(
                "All .StormReplay files in the selected folder "
                "and its subfolders will be processed."
            ),
            wraplength=700,
            foreground="#666"
        ).pack(anchor="w")

        self.run_button = ttk.Button(
            outer,
            text="Analyze replay folder",
            command=self.run
        )
        self.run_button.pack(anchor="w", pady=(22, 14))

        self.progress = ttk.Progressbar(
            outer,
            mode="determinate",
            maximum=100
        )
        self.progress.pack(fill="x")

        ttk.Label(
            outer,
            textvariable=self.status,
            wraplength=700
        ).pack(anchor="w", pady=(12, 0))

        ttk.Separator(outer).pack(fill="x", pady=20)

        ttk.Label(
            outer,
            text=(
                "Version 0.4.0 · Initial batch collection. "
                "Tactical coaching and validated event analysis "
                "are not implemented yet."
            ),
            wraplength=700
        ).pack(anchor="w")

    def browse(self):
        folder = filedialog.askdirectory(
            title="Select replay folder"
        )

        if folder:
            self.folder_path.set(folder)

    def run(self):
        folder_text = self.folder_path.get().strip()

        if not folder_text:
            messagebox.showwarning(
                "Folder required",
                "Please select a folder containing replay files."
            )
            return

        folder = Path(folder_text)

        if not folder.is_dir():
            messagebox.showerror(
                "Invalid folder",
                "The selected folder does not exist."
            )
            return

        replay_files = sorted(
            path for path in folder.rglob("*")
            if path.is_file()
            and path.suffix.lower() == ".stormreplay"
        )

        if not replay_files:
            messagebox.showinfo(
                "No replay files",
                "No .StormReplay files were found in this folder."
            )
            return

        confirm = messagebox.askyesno(
            "Start batch analysis",
            f"Found {len(replay_files)} replay file(s).\n\n"
            "Start collecting all player data?"
        )

        if not confirm:
            return

        self.run_button.config(state="disabled")
        self.progress["value"] = 0
        self.progress["maximum"] = len(replay_files)
        self.status.set(
            f"Preparing to analyze {len(replay_files)} replay(s)..."
        )

        threading.Thread(
            target=self._worker,
            args=(folder, replay_files),
            daemon=True
        ).start()

    def _worker(self, folder, replay_files):
        local_app_data = Path(
            os.environ.get(
                "LOCALAPPDATA",
                str(Path.home() / "AppData" / "Local")
            )
        )

        output_dir = (
            local_app_data
            / "HOTS_AI_Coach"
            / "outputs"
        )

        matches_dir = output_dir / "matches"
        matches_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        successful = []
        failed = []

        total = len(replay_files)

        for index, replay_path in enumerate(replay_files, start=1):
            self._messages.put((
                "progress",
                index - 1,
                total,
                f"Analyzing {index}/{total}: {replay_path.name}"
            ))

            try:
                result = analyze_replay(
                    str(replay_path),
                    selected_heroes=None,
                    progress=lambda msg: self._messages.put(
                        ("status", f"{replay_path.name}: {msg}")
                    )
                )

                relative_path = str(
                    replay_path.relative_to(folder)
                )

                file_hash = hashlib.sha1(
                    relative_path.encode("utf-8")
                ).hexdigest()[:8]

                output_name = (
                    f"{replay_path.stem}_{file_hash}_analysis.json"
                )

                output_path = matches_dir / output_name

                output_path.write_text(
                    json.dumps(
                        result,
                        ensure_ascii=False,
                        indent=2
                    ),
                    encoding="utf-8"
                )

                players = result.get("players", [])

                successful.append({
                    "source_file": replay_path.name,
                    "relative_path": relative_path,
                    "output_file": str(output_path),
                    "game_build": (
                        result.get("replay_version", {})
                        .get("m_baseBuild", "")
                    ),
                    "player_count": len(players),
                    "players": players,
                    "tracker_event_count": result.get(
                        "tracker_event_count", 0
                    ),
                    "game_event_count": result.get(
                        "game_event_count", 0
                    ),
                    "message_event_count": result.get(
                        "message_event_count", 0
                    ),
                })

            except Exception as exc:
                failed.append({
                    "source_file": replay_path.name,
                    "relative_path": str(
                        replay_path.relative_to(folder)
                    ),
                    "error": f"{type(exc).__name__}: {exc}"
                })

            self._messages.put((
                "progress",
                index,
                total,
                f"Finished {index}/{total}: {replay_path.name}"
            ))

        summary = {
            "selected_folder": str(folder),
            "total_files": total,
            "successful_files": len(successful),
            "failed_files": len(failed),
            "matches": successful,
            "failures": failed,
        }

        summary_json = output_dir / "batch_summary.json"
        summary_csv = output_dir / "batch_summary.csv"
        errors_json = output_dir / "batch_errors.json"

        try:
            summary_json.write_text(
                json.dumps(
                    summary,
                    ensure_ascii=False,
                    indent=2
                ),
                encoding="utf-8"
            )

            errors_json.write_text(
                json.dumps(
                    failed,
                    ensure_ascii=False,
                    indent=2
                ),
                encoding="utf-8"
            )

            with summary_csv.open(
                "w",
                newline="",
                encoding="utf-8-sig"
            ) as csv_file:
                writer = csv.writer(csv_file)

                writer.writerow([
                    "Replay File",
                    "Relative Path",
                    "Game Build",
                    "Player Count",
                    "Players",
                    "Tracker Events",
                    "Game Events",
                    "Message Events",
                    "Output JSON"
                ])

                for match in successful:
                    player_text = "; ".join(
                        f"{p.get('name') or 'Unknown'} "
                        f"({p.get('hero') or 'Unknown'})"
                        for p in match["players"]
                    )

                    writer.writerow([
                        match["source_file"],
                        match["relative_path"],
                        match["game_build"],
                        match["player_count"],
                        player_text,
                        match["tracker_event_count"],
                        match["game_event_count"],
                        match["message_event_count"],
                        match["output_file"],
                    ])

            self._messages.put((
                "complete",
                {
                    "total": total,
                    "success": len(successful),
                    "failed": len(failed),
                    "summary_json": summary_json,
                    "summary_csv": summary_csv,
                    "errors_json": errors_json,
                }
            ))

        except Exception as exc:
            self._messages.put((
                "fatal",
                f"Could not save batch summary: {type(exc).__name__}: {exc}"
            ))

    def _process_messages(self):
        try:
            while True:
                message = self._messages.get_nowait()
                message_type = message[0]

                if message_type == "status":
                    self.status.set(message[1])

                elif message_type == "progress":
                    _, current, total, status = message
                    self.progress["maximum"] = total
                    self.progress["value"] = current
                    self.status.set(status)

                elif message_type == "complete":
                    self.finish_batch(message[1])

                elif message_type == "fatal":
                    self.finish_error(message[1])

        except queue.Empty:
            pass

        self.after(100, self._process_messages)

    def finish_batch(self, result):
        self.run_button.config(state="normal")
        self.progress["value"] = result["total"]

        self.status.set(
            f"Completed: {result['success']} successful, "
            f"{result['failed']} failed."
        )

        messagebox.showinfo(
            "Batch analysis complete",
            f"Total replays: {result['total']}\n"
            f"Successful: {result['success']}\n"
            f"Failed: {result['failed']}\n\n"
            f"Summary CSV:\n{result['summary_csv']}\n\n"
            f"Summary JSON:\n{result['summary_json']}\n\n"
            f"Failed file list:\n{result['errors_json']}"
        )

    def finish_error(self, message):
        self.run_button.config(state="normal")
        self.status.set("Batch analysis could not be completed.")

        messagebox.showerror(
            "Batch analysis error",
            message
        )


def main():
    CoachApp().mainloop()
