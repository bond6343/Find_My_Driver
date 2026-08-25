"""Tkinter GUI for the AI Conversation Converter."""
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_AVAILABLE = True
except ImportError:
    DND_AVAILABLE = False

import settings as settings_module
from converter import ConversionCancelled, detect_and_parse, write_conversations

SUPPORTED_EXTENSIONS = (".json", ".zip")
DATE_FORMAT_OPTIONS = {
    "YYYY-MM-DD": "%Y-%m-%d",
    "MM-DD-YYYY": "%m-%d-%Y",
    "DD-MM-YYYY": "%d-%m-%Y",
    "YYYY_MM_DD": "%Y_%m_%d",
}


def _base_tk_class():
    return TkinterDnD.Tk if DND_AVAILABLE else tk.Tk


class ConverterApp(_base_tk_class()):
    def __init__(self):
        super().__init__()
        self.title("AI Conversation Converter")
        self.geometry("720x640")
        self.minsize(620, 520)

        self.settings = settings_module.load_settings()
        self.loaded_files = []
        self.detected_results = []  # list of (filepath, parser, conversations)
        self.queue = queue.Queue()
        self.worker_thread = None
        self.cancel_flag = threading.Event()

        self._build_widgets()
        self._poll_queue()

    # ---------------------------------------------------------------- layout
    def _build_widgets(self):
        menubar = tk.Menu(self)
        settings_menu = tk.Menu(menubar, tearoff=0)
        settings_menu.add_command(label="Settings...", command=self._open_settings)
        menubar.add_cascade(label="Options", menu=settings_menu)
        self.config(menu=menubar)

        container = ttk.Frame(self, padding=16)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)

        # Drop zone
        self.drop_frame = tk.Frame(container, bg="#e8edf5", height=110,
                                    highlightbackground="#8fa1c7", highlightthickness=2)
        self.drop_frame.pack(fill="x", pady=(0, 10))
        self.drop_frame.pack_propagate(False)
        drop_label_text = "Drag & drop export files here (JSON or ZIP)" if DND_AVAILABLE else \
            "Drag & drop unavailable — use Browse below"
        self.drop_label = tk.Label(self.drop_frame, text=drop_label_text, bg="#e8edf5",
                                    fg="#33425c", font=("Segoe UI", 11))
        self.drop_label.pack(expand=True)

        if DND_AVAILABLE:
            self.drop_frame.drop_target_register(DND_FILES)
            self.drop_frame.dnd_bind("<<Drop>>", self._on_drop)

        browse_row = ttk.Frame(container)
        browse_row.pack(fill="x", pady=(0, 10))
        ttk.Button(browse_row, text="Browse Files...", command=self._on_browse).pack(side="left")
        self.files_label = ttk.Label(browse_row, text="No files loaded")
        self.files_label.pack(side="left", padx=10)

        # Platform indicator
        self.platform_var = tk.StringVar(value="Detected: —")
        ttk.Label(container, textvariable=self.platform_var, font=("Segoe UI", 10, "bold")).pack(
            anchor="w", pady=(0, 10))

        # Output folder
        out_row = ttk.Frame(container)
        out_row.pack(fill="x", pady=(0, 10))
        ttk.Label(out_row, text="Output folder:").pack(side="left")
        self.output_var = tk.StringVar(value=self.settings["output_dir"])
        ttk.Entry(out_row, textvariable=self.output_var).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(out_row, text="Choose...", command=self._on_choose_output).pack(side="left")

        # Convert button + progress
        action_row = ttk.Frame(container)
        action_row.pack(fill="x", pady=(4, 10))
        self.convert_button = ttk.Button(action_row, text="Convert", command=self._on_convert,
                                          state="disabled")
        self.convert_button.pack(side="left")
        self.open_output_button = ttk.Button(action_row, text="Open Output Folder",
                                              command=self._on_open_output)
        self.open_output_button.pack(side="left", padx=8)

        self.progress = ttk.Progressbar(container, mode="determinate")
        self.progress.pack(fill="x", pady=(0, 4))
        self.progress_label = ttk.Label(container, text="")
        self.progress_label.pack(anchor="w", pady=(0, 10))

        # Log window
        ttk.Label(container, text="Log:").pack(anchor="w")
        log_frame = ttk.Frame(container)
        log_frame.pack(fill="both", expand=True)
        self.log_text = tk.Text(log_frame, height=14, state="disabled", wrap="word",
                                 bg="#111", fg="#ddd", font=("Consolas", 9))
        scrollbar = ttk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    # ---------------------------------------------------------------- helpers
    def _log(self, message: str):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _set_files(self, filepaths):
        valid = [f for f in filepaths if f.lower().endswith(SUPPORTED_EXTENSIONS) and os.path.isfile(f)]
        skipped = len(filepaths) - len(valid)
        if not valid:
            messagebox.showwarning("No supported files",
                                    "Please choose .json or .zip export files.")
            return
        if skipped:
            self._log(f"⚠ Ignored {skipped} unsupported file(s).")

        self.loaded_files = valid
        self.files_label.config(text=f"{len(valid)} file(s) loaded")
        self.platform_var.set("Detected: analyzing...")
        self.convert_button.config(state="disabled")
        self._run_in_background(self._detect_worker, valid)

    def _on_drop(self, event):
        filepaths = self.tk.splitlist(event.data)
        self._set_files(list(filepaths))

    def _on_browse(self):
        filepaths = filedialog.askopenfilenames(
            title="Select conversation export files",
            filetypes=[("Supported exports", "*.json *.zip"), ("All files", "*.*")],
        )
        if filepaths:
            self._set_files(list(filepaths))

    def _on_choose_output(self):
        chosen = filedialog.askdirectory(title="Choose output folder",
                                          initialdir=self.output_var.get() or str(Path.home()))
        if chosen:
            self.output_var.set(chosen)
            self.settings["output_dir"] = chosen
            settings_module.save_settings(self.settings)

    def _on_open_output(self):
        target = self.output_var.get()
        if not target:
            return
        os.makedirs(target, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(target)  # noqa: S606 - user-chosen local directory
        elif sys.platform == "darwin":
            subprocess.Popen(["open", target])
        else:
            subprocess.Popen(["xdg-open", target])

    def _open_settings(self):
        SettingsDialog(self, self.settings, self._on_settings_saved)

    def _on_settings_saved(self, new_settings):
        self.settings = new_settings
        self.output_var.set(self.settings["output_dir"])
        settings_module.save_settings(self.settings)
        self._log("Settings saved.")

    # ---------------------------------------------------------------- threading
    def _run_in_background(self, target, *args):
        self.cancel_flag.clear()
        self.worker_thread = threading.Thread(target=target, args=args, daemon=True)
        self.worker_thread.start()

    def _poll_queue(self):
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                if kind == "log":
                    self._log(payload)
                elif kind == "progress":
                    done, total = payload
                    self.progress.config(maximum=max(total, 1), value=done)
                    self.progress_label.config(text=f"{done} of {total}")
                elif kind == "detect_done":
                    self._handle_detect_done(payload)
                elif kind == "convert_done":
                    self._handle_convert_done(payload)
                elif kind == "error":
                    messagebox.showerror("Error", payload)
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _detect_worker(self, filepaths):
        try:
            results = detect_and_parse(filepaths, log=lambda m: self.queue.put(("log", m)))
            self.queue.put(("detect_done", results))
        except Exception as exc:
            self.queue.put(("error", f"Failed to analyze files:\n{exc}"))

    def _handle_detect_done(self, results):
        self.detected_results = results
        total_conversations = sum(len(convs) for _, _, convs in results)
        if not results or total_conversations == 0:
            self.platform_var.set("Detected: no conversations found")
            self.convert_button.config(state="disabled")
            return

        platforms = sorted({parser.platform_label for _, parser, _ in results})
        self.platform_var.set(f"Detected: {', '.join(platforms)} — {total_conversations} conversation(s) found")
        self.convert_button.config(state="normal")

    def _on_convert(self):
        if not self.detected_results:
            return
        output_dir = self.output_var.get().strip()
        if not output_dir:
            messagebox.showwarning("No output folder", "Choose an output folder first.")
            return
        self.settings["output_dir"] = output_dir
        settings_module.save_settings(self.settings)

        self.convert_button.config(state="disabled")
        self.progress.config(value=0)
        self.progress_label.config(text="")

        all_conversations = [(parser, conv) for _, parser, convs in self.detected_results for conv in convs]
        self._run_in_background(self._convert_worker, all_conversations, dict(self.settings))

    def _convert_worker(self, all_conversations, settings):
        try:
            summary = write_conversations(
                all_conversations,
                settings,
                progress_callback=lambda done, total: self.queue.put(("progress", (done, total))),
                log_callback=lambda m: self.queue.put(("log", m)),
                should_cancel=lambda: self.cancel_flag.is_set(),
            )
            self.queue.put(("convert_done", summary))
        except ConversionCancelled:
            self.queue.put(("log", "Conversion cancelled."))
            self.queue.put(("convert_done", None))
        except Exception as exc:
            self.queue.put(("error", f"Conversion failed:\n{exc}"))
            self.queue.put(("convert_done", None))

    def _handle_convert_done(self, summary):
        self.convert_button.config(state="normal")
        if summary:
            messagebox.showinfo(
                "Conversion complete",
                f"Converted {summary['converted']} / {summary['total']} conversations "
                f"({summary['skipped']} skipped, {summary['failed']} failed).",
            )


class SettingsDialog(tk.Toplevel):
    def __init__(self, parent, current_settings: dict, on_save):
        super().__init__(parent)
        self.title("Settings")
        self.geometry("460x260")
        self.resizable(False, False)
        self.on_save = on_save
        self.current_settings = dict(current_settings)
        self.transient(parent)
        self.grab_set()

        pad = {"padx": 14, "pady": 8}

        ttk.Label(self, text="Default output directory:").grid(row=0, column=0, sticky="w", **pad)
        self.output_var = tk.StringVar(value=self.current_settings["output_dir"])
        entry_row = ttk.Frame(self)
        entry_row.grid(row=1, column=0, sticky="ew", padx=14)
        ttk.Entry(entry_row, textvariable=self.output_var, width=40).pack(side="left", fill="x", expand=True)
        ttk.Button(entry_row, text="Choose...", command=self._choose_dir).pack(side="left", padx=6)

        self.subfolder_var = tk.BooleanVar(value=self.current_settings["create_platform_subfolder"])
        ttk.Checkbutton(self, text="Create a platform subfolder automatically (e.g. ChatGPT-Conversations/)",
                         variable=self.subfolder_var).grid(row=2, column=0, sticky="w", **pad)

        self.skip_var = tk.BooleanVar(value=self.current_settings["skip_short_conversations"])
        ttk.Checkbutton(self, text="Skip conversations with 0 or 1 messages",
                         variable=self.skip_var).grid(row=3, column=0, sticky="w", **pad)

        ttk.Label(self, text="Date format for filenames:").grid(row=4, column=0, sticky="w", **pad)
        current_label = next(
            (label for label, fmt in DATE_FORMAT_OPTIONS.items()
             if fmt == self.current_settings["date_format"]),
            "YYYY-MM-DD",
        )
        self.date_format_var = tk.StringVar(value=current_label)
        ttk.Combobox(self, textvariable=self.date_format_var, values=list(DATE_FORMAT_OPTIONS.keys()),
                     state="readonly", width=20).grid(row=5, column=0, sticky="w", padx=14)

        button_row = ttk.Frame(self)
        button_row.grid(row=6, column=0, sticky="e", padx=14, pady=16)
        ttk.Button(button_row, text="Cancel", command=self.destroy).pack(side="left", padx=6)
        ttk.Button(button_row, text="Save", command=self._save).pack(side="left")

    def _choose_dir(self):
        chosen = filedialog.askdirectory(title="Choose default output folder",
                                          initialdir=self.output_var.get() or str(Path.home()))
        if chosen:
            self.output_var.set(chosen)

    def _save(self):
        new_settings = {
            "output_dir": self.output_var.get().strip() or self.current_settings["output_dir"],
            "create_platform_subfolder": self.subfolder_var.get(),
            "skip_short_conversations": self.skip_var.get(),
            "date_format": DATE_FORMAT_OPTIONS.get(self.date_format_var.get(), "%Y-%m-%d"),
        }
        self.on_save(new_settings)
        self.destroy()
