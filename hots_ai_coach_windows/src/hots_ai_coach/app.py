import json
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from .replay import analyze_replay

class CoachApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("HOTS AI Coach")
        self.geometry("720x470")
        self.minsize(620, 420)
        self.replay_path = tk.StringVar()
        self.heroes = tk.StringVar()
        self.status = tk.StringVar(value="Select a .StormReplay file to begin.")
        self._build()

    def _build(self):
        outer = ttk.Frame(self, padding=20)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="HOTS AI Coach", font=("Segoe UI", 20, "bold")).pack(anchor="w")
        ttk.Label(outer, text="Replay analysis · All matches · Selected heroes · Detailed analysis").pack(anchor="w", pady=(2, 18))

        ttk.Label(outer, text="Replay file").pack(anchor="w")
        row = ttk.Frame(outer)
        row.pack(fill="x", pady=(4, 14))
        ttk.Entry(row, textvariable=self.replay_path).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Browse...", command=self.browse).pack(side="left", padx=(8, 0))

        ttk.Label(outer, text="Heroes to focus on (comma-separated; optional)").pack(anchor="w")
        ttk.Entry(outer, textvariable=self.heroes).pack(fill="x", pady=(4, 14))
        ttk.Label(outer, text="Example: Jaina, Diablo, Valla", foreground="#666").pack(anchor="w")

        self.run_button = ttk.Button(outer, text="Analyze replay", command=self.run)
        self.run_button.pack(anchor="w", pady=(20, 12))
        self.progress = ttk.Progressbar(outer, mode="indeterminate")
        self.progress.pack(fill="x")
        ttk.Label(outer, textvariable=self.status, wraplength=660).pack(anchor="w", pady=(10, 0))

        ttk.Separator(outer).pack(fill="x", pady=18)
        ttk.Label(
            outer,
            text="Version 0.3.0 · Initial extraction only. Tactical coaching and reliable hero/player mapping are not implemented yet.",
            wraplength=660
        ).pack(anchor="w")

    def browse(self):
        path = filedialog.askopenfilename(
            title="Select Heroes of the Storm replay",
            filetypes=[("Heroes of the Storm Replay", "*.StormReplay"), ("All files", "*.*")]
        )
        if path:
            self.replay_path.set(path)

    def run(self):
        path = self.replay_path.get().strip()
        if not path:
            messagebox.showwarning("Replay required", "Please select a .StormReplay file.")
            return
        heroes_text = self.heroes.get()
        heroes = [x.strip() for x in heroes_text.split(",") if x.strip()]

        self.run_button.config(state="disabled")
        self.progress.start(10)
        self.status.set("Starting analysis...")

        def update_status(message):
            self.after(0, lambda: self.status.set(message))

        def worker():
            try:
                heroes_text = self.heroes.get()
                heroes = [x.strip() for x in heroes_text.split(",") if x.strip()]
                result = analyze_replay(path, heroes, update_status)
                output_dir = Path.home() / "Documents" / "HOTS_AI_Coach" / "outputs"
                output_dir.mkdir(parents=True, exist_ok=True)
                output_path = output_dir / (Path(path).stem + "_analysis.json")
                output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
                self.after(0, lambda: self.finish_success(output_path))
except Exception as exc:
                error_message = f"{type(exc).__name__}: {exc}"
                self.after(0, self.finish_error, error_message)

        threading.Thread(target=worker, daemon=True).start()

    def finish_success(self, output_path):
        self.progress.stop()
        self.run_button.config(state="normal")
        self.status.set(f"Analysis saved: {output_path}")
        messagebox.showinfo("Analysis complete", f"Saved analysis JSON:\n{output_path}")

    def finish_error(self, message):
        self.progress.stop()
        self.run_button.config(state="normal")
        self.status.set("Analysis failed.")
        messagebox.showerror("Analysis failed", message)

def main():
    CoachApp().mainloop()
