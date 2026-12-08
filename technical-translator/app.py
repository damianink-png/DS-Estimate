"""Desktop entry point for the technical document translator."""
import csv
import json
import queue
import sqlite3
import sys
import threading
import time
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, font, messagebox, ttk
from zipfile import BadZipFile

from tkinterdnd2 import COPY, DND_FILES, TkinterDnD

from engine import approve, translate_checked, translate_file
from export import write_pdf, write_report
from office import TYPES, write_office
from quality import coating_terms, findings, load_glossary, relevant_terms
from runtime import local_runtime, models

ROOT = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
VERSION = "1.1.0"
BG, PANEL, TEXT, MUTED = "#edf1f7", "#ffffff", "#19273a", "#52637a"
BORDER, ACCENT = "#d6dfec", "#2159c8"
NAV, NAV_FIELD, NAV_MUTED = "#14243a", "#20354e", "#b0c1d5"
GOOD, WARN, BAD = "#176445", "#8a520a", "#a5283e"
LANGUAGE_NAMES = {"Angielski": "en", "Polski": "pl", "Niemiecki": "de"}
DOCUMENT_TYPES = {".pdf", ".txt", *TYPES}


class Application(TkinterDnD.Tk):
    def __init__(self, parallelism=1):
        super().__init__()
        self.title(f"DS Lingua {VERSION}")
        self.geometry("1220x780")
        self.minsize(950, 640)
        self.parallelism = parallelism
        self.configure(background=BG)
        families = {name.casefold() for name in font.families(self)}
        self.font_family = "Segoe UI" if "segoe ui" in families else "DejaVu Sans"
        self.files = []
        self.results = {}
        self.events = queue.Queue()
        self.cancelled = threading.Event()
        self.active = None
        self.started_at = None
        self.live = []
        self.preview = None
        self.source, self.target = tk.StringVar(value="Angielski"), tk.StringVar(value="Polski")
        self.models = {}
        self.model = tk.StringVar()
        self.ocr = tk.BooleanVar(value=True)
        self.drawing = tk.BooleanVar(value=False)
        self.use_memory = tk.BooleanVar(value=True)
        self.profile = tk.StringVar(value="Dokładny")
        self.notice = tk.StringVar(value="PDF, DOCX, XLSX, TXT")
        self.document_title = tk.StringVar()
        self.engine_status = tk.StringVar(value="Łączenie z silnikiem lokalnym…")
        self.activity = tk.StringVar(value="Gotowe do dodania dokumentu")
        self.detail = tk.StringVar(value="Wybierz plik oraz język tłumaczenia.")
        self.clock = tk.StringVar()
        self.percent = tk.StringVar()
        self.build()
        self.load_models()
        self.after(70, self.drain)

    def style_widgets(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TButton", font=(self.font_family, 10), padding=(10, 6),
                        background=PANEL, foreground=TEXT, bordercolor=BORDER,
                        lightcolor=PANEL, darkcolor=PANEL, relief="flat")
        style.map("TButton", background=[("disabled", BG), ("active", "#e4ebfc")],
                  foreground=[("disabled", "#64748b")])
        style.configure("Primary.TButton", font=(self.font_family, 10, "bold"), padding=(15, 7),
                        background=ACCENT, foreground="#ffffff", bordercolor=ACCENT,
                        lightcolor=ACCENT, darkcolor=ACCENT, relief="flat")
        style.map("Primary.TButton", background=[("disabled", "#e1e7f2"), ("active", "#2447b1")],
                  foreground=[("disabled", "#526581"), ("!disabled", "#ffffff")])
        style.configure("Nav.TButton", font=(self.font_family, 9), padding=(9, 5), background=NAV_FIELD,
                        foreground=PANEL, bordercolor="#45617e", lightcolor=NAV_FIELD,
                        darkcolor=NAV_FIELD, relief="flat")
        style.map("Nav.TButton", background=[("disabled", NAV), ("active", "#334e6b")],
                  foreground=[("disabled", "#92a7c0"), ("!disabled", PANEL)])
        style.configure("TCheckbutton", font=(self.font_family, 9), padding=(2, 2),
                        background=PANEL, foreground=TEXT, indicatorbackground=PANEL)
        style.map("TCheckbutton", background=[("active", PANEL)])
        style.configure("TCombobox", padding=(6, 3), bordercolor=BORDER, arrowsize=13,
                        fieldbackground=PANEL, background=PANEL, foreground=TEXT)
        style.map("TCombobox", fieldbackground=[("readonly", PANEL)], selectbackground=[("readonly", PANEL)],
                  selectforeground=[("readonly", TEXT)])
        style.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor="#e3eaf7",
                        bordercolor="#e3eaf7", lightcolor=ACCENT, darkcolor=ACCENT, thickness=8)
        style.configure("TPanedwindow", background=BG)
        style.configure("Sash", sashthickness=7)
        style.configure("TScrollbar", background="#dce4f1", troughcolor=BG, bordercolor=BG, arrowsize=11)
        style.configure("Nav.Vertical.TScrollbar", background="#536d8b", troughcolor=NAV_FIELD,
                        bordercolor=NAV_FIELD, arrowcolor=PANEL)

    @staticmethod
    def card(parent):
        return tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)

    def label(self, parent, text="", *, background=PANEL, color=TEXT, size=10, bold=False, **kwargs):
        face = (self.font_family, size, "bold" if bold else "normal")
        return tk.Label(parent, text=text, bg=background, fg=color, font=face, anchor="w", **kwargs)

    def build(self):
        self.style_widgets()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = tk.Frame(self, bg=NAV, padx=21, pady=11)
        header.grid(row=0, column=0, sticky="ew")
        self.label(header, "DS Lingua", background=NAV, color=PANEL,
                   size=20, bold=True).pack(side="left")
        self.label(header, VERSION, background=NAV, color="#9eb4d0", size=9).pack(side="left", padx=12)
        self.engine_label = self.label(header, textvariable=self.engine_status, background=NAV, color="#c5d5e8")
        self.engine_label.pack(side="right")

        layout = tk.Frame(self, bg=BG)
        layout.grid(row=1, column=0, sticky="nsew")
        layout.columnconfigure(1, weight=1)
        layout.rowconfigure(0, weight=1)

        sidebar = tk.Frame(layout, bg=NAV, padx=13, pady=11)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.columnconfigure(0, weight=1, minsize=206)
        sidebar.rowconfigure(3, weight=1, minsize=50)
        sidebar.rowconfigure(5, weight=2, minsize=70)
        self.label(sidebar, "Dokumenty", background=NAV, color=PANEL, bold=True, size=12).grid(
            row=0, column=0, sticky="ew", pady=(0, 7))
        drop = tk.Frame(sidebar, bg=NAV_FIELD, highlightthickness=1, highlightbackground="#45617e")
        drop.grid(row=1, column=0, sticky="ew")
        drop_hint = self.label(drop, "Upuść pliki tutaj", background=NAV_FIELD, color=PANEL, bold=True, size=10)
        drop_hint.pack(pady=(9, 3))
        add = ttk.Button(drop, text="Dodaj z dysku…", style="Nav.TButton", command=self.add)
        add.pack(fill="x", padx=9, pady=(0, 8))
        self.label(sidebar, textvariable=self.notice, background=NAV, color=NAV_MUTED, size=9,
                   wraplength=204, justify="left").grid(row=2, column=0, sticky="ew", pady=5)
        self.listbox = self.sidebar_list(sidebar, row=3, height=2)
        self.listbox.bind("<<ListboxSelect>>", lambda _: self.show())
        self.label(sidebar, "Fragmenty · ! do sprawdzenia", background=NAV, color=NAV_MUTED, bold=True, size=9).grid(
            row=4, column=0, sticky="ew", pady=(12, 4))
        self.fragments = self.sidebar_list(sidebar, row=5, height=3)
        self.fragments.bind("<<ListboxSelect>>", self.show_fragment)
        self.fragments.bind("<Double-1>", lambda _: self.edit())
        self.edit_button = ttk.Button(sidebar, text="Popraw fragment", style="Nav.TButton",
                                      state="disabled", command=self.edit)
        self.edit_button.grid(row=6, column=0, sticky="ew", pady=(7, 4))
        self.full_button = ttk.Button(sidebar, text="Pokaż cały dokument", style="Nav.TButton",
                                      state="disabled", command=self.show)
        self.full_button.grid(row=7, column=0, sticky="ew")

        workspace = tk.Frame(layout, bg=BG, padx=14, pady=10)
        workspace.grid(row=0, column=1, sticky="nsew")
        workspace.columnconfigure(0, weight=1)
        workspace.rowconfigure(4, weight=1, minsize=150)
        self.label(workspace, textvariable=self.document_title, background=BG, bold=True, size=14,
                   width=1).grid(row=0, column=0, sticky="ew", pady=(0, 7))

        controls = self.card(workspace)
        controls.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        for column, title, variable, values, width in (
            (0, "Język dokumentu", self.source, tuple(LANGUAGE_NAMES), 12),
            (1, "Język tłumaczenia", self.target, tuple(LANGUAGE_NAMES), 12),
            (2, "Tryb", self.profile, ("Dokładny", "Szybki"), 10),
        ):
            self.label(controls, title, color=MUTED, size=9).grid(row=0, column=column, sticky="w", padx=9, pady=(5, 0))
            ttk.Combobox(controls, textvariable=variable, values=values, state="readonly",
                         width=width, font=(self.font_family, 10)).grid(row=1, column=column, sticky="ew", padx=9, pady=(1, 7))
        controls.columnconfigure(3, weight=1)
        ttk.Button(controls, text="Opcje…", command=self.toggle_options).grid(row=1, column=4, padx=(4, 9), pady=(0, 6))

        self.options = self.card(workspace)
        self.options.columnconfigure(4, weight=1)
        self.label(self.options, "Model", color=MUTED, size=9).grid(row=0, column=0, sticky="w", padx=(9, 5), pady=4)
        self.model_box = ttk.Combobox(self.options, textvariable=self.model, state="readonly", width=20)
        self.model_box.grid(row=0, column=1, sticky="w", pady=4)
        self.refresh = ttk.Button(self.options, text="Odśwież", command=self.load_models)
        self.refresh.grid(row=0, column=2, padx=5, pady=4)
        ttk.Button(self.options, text="Słownik CSV…", command=self.import_glossary).grid(row=0, column=3, padx=5, pady=4)
        options_row = tk.Frame(self.options, bg=PANEL)
        options_row.grid(row=1, column=0, columnspan=5, sticky="ew", padx=8, pady=(0, 4))
        for title, variable in (("OCR skanów", self.ocr), ("Rysunek techniczny", self.drawing),
                                ("Korzystaj z pamięci", self.use_memory)):
            ttk.Checkbutton(options_row, text=title, variable=variable).pack(side="left", padx=(0, 8))
        self.label(self.options, "Tryb Szybki pomija ponowienia modelu i nadal sprawdza liczby oraz terminy.",
                   color=MUTED, size=9, wraplength=510, justify="left").grid(
            row=2, column=0, columnspan=5, sticky="ew", padx=9, pady=(0, 7))

        activity_card = self.card(workspace)
        activity_card.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        activity_card.columnconfigure(0, weight=1)
        self.activity_label = self.label(activity_card, textvariable=self.activity, bold=True, size=11)
        self.activity_label.grid(row=0, column=0, sticky="ew", padx=10, pady=(7, 3))
        self.start_button = ttk.Button(activity_card, text="Tłumacz", style="Primary.TButton", command=self.start_translation)
        self.start_button.grid(row=0, column=1, padx=(4, 4), pady=4)
        self.stop_button = ttk.Button(activity_card, text="Przerwij", state="disabled", command=self.stop_translation)
        self.stop_button.grid(row=0, column=2, padx=4, pady=4)
        self.export_button = ttk.Button(activity_card, text="Eksportuj", state="disabled", command=self.export)
        self.export_button.grid(row=0, column=3, padx=(4, 9), pady=4)
        self.progress = ttk.Progressbar(activity_card, maximum=100, mode="determinate")
        self.progress.grid(row=1, column=0, columnspan=2, sticky="ew", padx=(10, 4), pady=3)
        self.label(activity_card, textvariable=self.percent, bold=True, color=ACCENT).grid(row=1, column=2)
        self.label(activity_card, textvariable=self.clock, color=MUTED).grid(row=1, column=3)
        detail = self.label(activity_card, textvariable=self.detail, color=MUTED, size=9, justify="left")
        detail.grid(row=2, column=0, columnspan=4, sticky="ew", padx=10, pady=(1, 7))
        activity_card.bind("<Configure>", lambda event: detail.configure(wraplength=max(200, event.width - 22)))

        compare = ttk.PanedWindow(workspace, orient="horizontal")
        compare.grid(row=4, column=0, sticky="nsew")
        self.original = self.reader(compare, "Oryginał")
        self.translation = self.reader(compare, "Tłumaczenie", color=ACCENT)

        review = self.card(workspace)
        review.grid(row=5, column=0, sticky="ew", pady=(8, 0))
        self.label(review, "Kontrola wymiarów i oznaczeń", bold=True, size=9).pack(anchor="w", padx=10, pady=(4, 0))
        self.findings = self.reader_text(review, height=2, font=(self.font_family, 9))
        for widget in (self, drop, add, drop_hint, self.listbox):
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop:DND_Files>>", self.drop_files)
        self.bind("<Control-o>", lambda _: self.add())
        self.show()

    def toggle_options(self):
        if self.options.winfo_manager():
            self.options.grid_remove()
        else:
            self.options.grid(row=2, column=0, sticky="ew", pady=(0, 8))

    def sidebar_list(self, sidebar, *, row, height):
        frame = tk.Frame(sidebar, bg=NAV_FIELD, highlightbackground="#405875", highlightthickness=1)
        frame.grid(row=row, column=0, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        box = tk.Listbox(frame, bg=NAV_FIELD, fg=PANEL, selectbackground="#2f5b98", selectforeground=PANEL,
                         highlightthickness=0, borderwidth=0, exportselection=False,
                         activestyle="none", height=height, width=24, font=(self.font_family, 9))
        scroll = ttk.Scrollbar(frame, command=box.yview, style="Nav.Vertical.TScrollbar")
        box.configure(yscrollcommand=scroll.set)
        box.grid(row=0, column=0, sticky="nsew", padx=4, pady=2)
        scroll.grid(row=0, column=1, sticky="ns")
        return box

    def reader(self, workspace, title, *, color=TEXT):
        panel = self.card(workspace)
        workspace.add(panel, weight=1)
        self.label(panel, title, bold=True, size=12, color=color).pack(anchor="w", padx=12, pady=(8, 4))
        return self.reader_text(panel, height=6, font=(self.font_family, 11))

    @staticmethod
    def reader_text(panel, *, height, font):
        body = tk.Frame(panel, bg=PANEL)
        body.pack(fill="both", expand=True)
        text = tk.Text(body, bg=PANEL, fg=TEXT, wrap="word", padx=11, pady=5, height=height, width=25,
                       relief="flat", highlightthickness=0, state="disabled", font=font, spacing3=3)
        text.tag_configure("placeholder", foreground=MUTED)
        scroll = ttk.Scrollbar(body, command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y", padx=(0, 4), pady=4)
        text.pack(fill="both", expand=True, padx=(0, 2))
        return text

    def add(self):
        names = filedialog.askopenfilenames(parent=self, filetypes=[("Dokumenty", "*.pdf *.txt *.docx *.xlsx")])
        self.add_files(names)

    def drop_files(self, event):
        data = event.data
        try:
            names = self.tk.splitlist(data)
        except tk.TclError:
            names = ()
        # Some drag sources send a single unquoted path instead of a Tcl list.
        if isinstance(data, str) and names != (data,) and self.supported_file(Path(data)):
            names = (data,)
        if not names:
            self.notice.set("Nie udało się odczytać upuszczonych plików.")
            return "refuse_drop"
        self.add_files(names)
        return COPY

    @staticmethod
    def supported_file(path):
        try:
            return path.suffix.lower() in DOCUMENT_TYPES and path.is_file()
        except OSError:
            return False

    def add_files(self, names):
        first = len(self.files)
        ignored = 0
        for name in names:
            path = Path(name)
            if not self.supported_file(path):
                ignored += 1
            elif path not in self.files:
                self.files.append(path)
                self.listbox.insert("end", path.name)
        added = len(self.files) - first
        if added:
            self.notice.set(f"Dokumenty na liście · {len(self.files)}")
            if not self.active:
                self.listbox.selection_clear(0, "end")
                self.listbox.selection_set(first)
                self.listbox.see(first)
                self.clock.set("")
                self.set_progress(0, 0)
                self.set_activity("Dokument dodany", "Ustaw języki i kliknij Tłumacz.")
                self.show()
        if ignored:
            self.notice.set(f"Pominięte pliki · {ignored}. Obsługa PDF, DOCX, XLSX i TXT.")

    def selected(self):
        selection = self.listbox.curselection()
        return self.files[selection[0]] if selection else None

    def load_models(self):
        self.refresh.configure(state="disabled")
        self.engine_status.set("Łączenie z silnikiem lokalnym…")

        def run():
            try:
                self.events.put(("models", models()))
            except OSError:
                self.events.put(("model_error", None))
        threading.Thread(target=run, daemon=True).start()

    def set_activity(self, title, detail, color=TEXT):
        self.activity.set(title)
        self.detail.set(detail)
        self.activity_label.configure(fg=color)

    def set_progress(self, completed, total, *, animated=False):
        mode = "indeterminate" if animated else "determinate"
        if self.progress["mode"] != mode:
            self.progress.stop()
            self.progress.configure(mode=mode, value=0)
            if animated:
                self.progress.start(18)
        if not animated:
            self.progress["value"] = completed * 100 / total if total else 0
        self.percent.set(f"{completed * 100 // total}%" if total else "")

    def start_translation(self):
        path, model = self.selected(), self.model.get()
        if self.active or not path or not model:
            return
        source, target = LANGUAGE_NAMES[self.source.get()], LANGUAGE_NAMES[self.target.get()]
        if source == target:
            self.clock.set("")
            self.set_progress(0, 0)
            self.set_activity("Wybierz różne języki", "Ustaw inny język dokumentu i język tłumaczenia.", WARN)
            return
        self.active = path
        self.started_at = time.monotonic()
        self.clock.set("0:00")
        self.live = []
        self.preview = None
        self.stop_button.configure(state="normal")
        self.cancelled.clear()
        self.set_progress(0, 0, animated=True)
        self.set_activity("Odczyt dokumentu", path.name, ACCENT)
        self.show()
        digest = self.models.get(model)
        ocr, drawing, use_memory = self.ocr.get(), self.drawing.get(), self.use_memory.get()
        retry = self.profile.get() == "Dokładny"
        parallelism = self.parallelism if model == "translategemma:4b" else 1

        def run():
            try:
                glossary = load_glossary(ROOT / "data" / "glossary.csv", source, target)
                result = translate_file(path, source, target, model, ROOT / "data" / "memory.sqlite",
                                        lambda _: None, self.cancelled.is_set, digest, ocr, glossary, retry, drawing,
                                        on_progress=lambda detail: self.events.put(("progress", detail)),
                                        on_segment=lambda item: self.events.put(("segment", item)),
                                        parallelism=parallelism, use_memory=use_memory)
                self.events.put(("result", result))
            except Exception as error:
                self.events.put(("error", str(error)))
        threading.Thread(target=run, daemon=True).start()

    def stop_translation(self):
        if self.active:
            self.cancelled.set()
            self.stop_button.configure(state="disabled")
            self.set_activity("Przerywanie…", f"{self.active.name} · trwa kończenie bieżącej operacji", WARN)

    def apply_progress(self, update):
        if self.cancelled.is_set():
            return
        self.set_progress(update.completed, update.total, animated=not update.total)
        if update.stage == "read":
            title = "Odczyt dokumentu"
            step = f"Strony PDF · {update.completed}/{update.total}" if update.total else "Otwieranie pliku…"
        elif update.stage == "ocr":
            title = "Rozpoznawanie skanu · OCR"
            step = f"Strona {update.position} · zeskanowane strony {update.completed}/{update.total}"
        else:
            title = "Tłumaczenie w toku"
            location = "strona" if self.active.suffix.lower() == ".pdf" else "pozycja"
            step = f"Fragmenty {update.completed}/{update.total} · {location} {update.position}"
            if update.preview:
                self.preview = update.preview
                step += " · ładowanie modelu może opóźnić pierwszy fragment"
                if self.selected() == self.active and not self.live:
                    self.fill(self.original, self.preview)
        self.set_activity(title, f"{self.active.name}  ·  {step}", ACCENT)

    def finish(self, result=None, error=None):
        path = self.active
        self.active = None
        self.started_at = None
        self.live = []
        self.preview = None
        self.stop_button.configure(state="disabled")
        self.set_progress(1 if result else 0, 1 if result else 0)
        if error is not None:
            self.set_activity("Nie udało się przetłumaczyć", f"{path.name} · {error}", BAD)
        elif result is None:
            self.set_activity("Przerwano tłumaczenie", path.name, WARN)
        else:
            self.results[path] = result
            failed = sum(item.failed for item in result.segments)
            translated = len(result.segments) - failed
            warnings = sum(bool(item.notes) for item in result.segments if not item.failed)
            detail = f"{path.name} · przetłumaczone fragmenty {translated}/{len(result.segments)}"
            if result.missing:
                detail += f" · strony bez tekstu {len(result.missing)}"
            if warnings:
                detail += f" · do sprawdzenia {warnings}"
            if result.hits:
                detail += f" · z pamięci {result.hits}"
            if not translated:
                self.set_activity("Brak tłumaczenia", detail, BAD)
            elif failed or result.missing:
                self.set_activity("Zakończono z brakami", detail, WARN)
            elif warnings:
                self.set_activity("Tłumaczenie gotowe · do sprawdzenia", detail, WARN)
            else:
                self.set_activity("Tłumaczenie gotowe", detail, GOOD)
        self.show()

    def drain(self):
        while not self.events.empty():
            kind, data = self.events.get_nowait()
            if kind == "progress":
                self.apply_progress(data)
            elif kind == "segment":
                self.live.append(data)
                if self.selected() == self.active:
                    self.append_live(data)
            elif kind in ("models", "model_error"):
                self.refresh.configure(state="normal")
                self.models = {item["name"]: item.get("digest") for item in (data or ())
                               if not item["name"].endswith(":cloud") and not item.get("remote_host")}
                self.model_box.configure(values=list(self.models))
                self.model.set("translategemma:4b" if "translategemma:4b" in self.models else next(iter(self.models), ""))
                if self.models:
                    self.engine_status.set("Silnik lokalny gotowy")
                    self.engine_label.configure(fg="#a7efd3")
                else:
                    self.engine_status.set("Brak połączenia z Ollamą" if kind == "model_error" else "Brak modelu lokalnego")
                    self.engine_label.configure(fg="#ffcdac")
                self.sync_actions()
            elif kind == "result":
                self.finish(result=data)
            elif kind == "error":
                self.finish(error=None if self.cancelled.is_set() else data)
        if self.started_at is not None:
            minutes, seconds = divmod(int(time.monotonic() - self.started_at), 60)
            self.clock.set(f"{minutes}:{seconds:02}")
        self.after(70, self.drain)

    def sync_actions(self):
        path = self.selected()
        result = self.results.get(path) if path != self.active else None
        self.start_button.configure(state="normal" if path and self.model.get() and not self.active else "disabled")
        self.export_button.configure(state="normal" if result and any(not item.failed for item in result.segments) else "disabled")
        self.full_button.configure(state="normal" if result else "disabled")
        self.edit_button.configure(state="normal" if result and self.fragments.curselection() else "disabled")

    @staticmethod
    def fill(widget, text, *, placeholder=False):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text, "placeholder" if placeholder else ())
        widget.configure(state="disabled")

    def import_glossary(self):
        name = filedialog.askopenfilename(filetypes=[("Słownik CSV", "*.csv")])
        if not name:
            return
        try:
            path = Path(name)
            with path.open(encoding="utf-8-sig", newline="") as file:
                rows = list(csv.DictReader(file))
            if not rows:
                raise ValueError("Słownik nie zawiera pozycji.")
            for source, target in {((row.get("source_language") or "").strip(),
                                    (row.get("target_language") or "").strip()) for row in rows}:
                if source not in ("en", "de", "pl") or target not in ("en", "de", "pl") or source == target:
                    raise ValueError("Słownik musi określać dwa różne języki spośród en, de i pl.")
                load_glossary(path, source, target)
            destination = ROOT / "data" / "glossary.csv"
            destination.parent.mkdir(exist_ok=True)
            pending = destination.with_suffix(".tmp")
            pending.write_bytes(path.read_bytes())
            pending.replace(destination)
            self.notice.set(f"Zapisano słownik · {len(rows)} pozycji.")
        except (OSError, ValueError, csv.Error) as error:
            messagebox.showerror("Słownik", str(error))

    def show(self):
        self.fragments.delete(0, "end")
        path = self.selected()
        self.document_title.set(path.name if path else "Wybierz dokument")
        self.sync_actions()
        if self.active and path == self.active:
            location = "Pozycja" if path.suffix.lower() in TYPES else "Strona"
            for index, item in enumerate(self.live, 1):
                self.list_fragment(index, item, location)
            if self.live:
                self.fill(self.original, self.format_items(self.live, "original", location))
                self.fill(self.translation, self.format_items(self.live, "translation", location))
            else:
                self.fill(self.original, self.preview or "Trwa odczyt dokumentu…", placeholder=not self.preview)
                self.fill(self.translation, "Czekam na pierwszy przetłumaczony fragment…", placeholder=True)
            self.fill(self.findings, "Uwagi pojawią się w wyniku tłumaczenia.", placeholder=True)
            return
        result = self.results.get(path)
        if not result:
            self.fill(self.original, "Tekst pojawi się po odczycie dokumentu." if path else
                      "Przeciągnij dokument do okna lub wybierz go z dysku.", placeholder=True)
            self.fill(self.translation, "Kliknij Tłumacz, aby rozpocząć." if path else
                      "Tu pojawi się przekład.", placeholder=True)
            self.fill(self.findings, "", placeholder=True)
            return
        location = "Pozycja" if result.office_digest else "Strona"
        for index, item in enumerate(result.segments, 1):
            self.list_fragment(index, item, location)
        self.fill(self.original, self.format_segments(result, "original"))
        self.fill(self.translation, self.format_segments(result, "translation"))
        notes = [f"Fragment {index} · {location.lower()} {item.page} · {note}"
                 for index, item in enumerate(result.segments, 1) for note in item.notes]
        notes.extend(f"Strona {page} — brak tekstu, wymagane OCR." for page in result.missing)
        if result.office_digest:
            notes.append("Kopia Office tłumaczy proste akapity i komórki tekstowe. Pola i złożone fragmenty pomija.")
        self.fill(self.findings, "\n".join(notes) or "Kontrola automatyczna nie zgłosiła uwag.")

    def list_fragment(self, index, item, location):
        marker = "×" if item.failed else "✓" if item.approved else "!" if item.notes else " "
        self.fragments.insert("end", f"{marker}  {location} {item.page} · fragment {index}")

    def append_live(self, item):
        index = len(self.live)
        location = "Pozycja" if self.active.suffix.lower() in TYPES else "Strona"
        self.list_fragment(index, item, location)
        new_page = index == 1 or self.live[-2].page != item.page
        heading = f"{location} {item.page}\n\n" if new_page else ""
        translation = item.translation if not item.failed else "[Brak tłumaczenia fragmentu]"
        for widget, value in ((self.original, item.original), (self.translation, translation)):
            if index == 1:
                self.fill(widget, heading + value)
            else:
                widget.configure(state="normal")
                widget.insert("end-1c", "\n\n" + heading + value)
                widget.configure(state="disabled")

    def selected_fragment(self):
        path = self.selected()
        result = self.results.get(path) if path != self.active else None
        selection = self.fragments.curselection()
        if result and selection:
            return result, selection[0]
        return None, None

    def show_fragment(self, _event=None):
        self.sync_actions()
        result, index = self.selected_fragment()
        if result is None:
            return
        item = result.segments[index]
        self.fill(self.original, item.original)
        self.fill(self.translation, item.translation or "[Brak tłumaczenia fragmentu]")
        self.fill(self.findings, "\n".join(item.notes) or (
            "Zatwierdzono ręcznie." if item.approved else "Kontrola automatyczna nie zgłosiła uwag."
        ))

    def edit(self):
        result, index = self.selected_fragment()
        if result is None:
            return
        item = result.segments[index]
        dialog = tk.Toplevel(self)
        location = "Pozycja" if result.office_digest else "Strona"
        dialog.title(f"{location} {item.page} · fragment {index + 1}")
        dialog.transient(self)
        dialog.grab_set()
        dialog.geometry("900x470")
        panes = tk.PanedWindow(dialog, sashwidth=7)
        panes.pack(fill="both", expand=True, padx=10, pady=10)
        source = tk.Text(panes, wrap="word")
        target = tk.Text(panes, wrap="word")
        panes.add(source, width=420)
        panes.add(target, width=420)
        self.fill(source, item.original)
        target.insert("1.0", item.translation)
        bar = ttk.Frame(dialog)
        bar.pack(fill="x", padx=10, pady=(0, 10))

        def save(approved):
            text = target.get("1.0", "end-1c").strip()
            if not text:
                messagebox.showerror("Edycja", "Wpisz tłumaczenie.", parent=dialog)
                return
            notes = findings(item.original, text, result.source, result.target,
                             relevant_terms(item.original, result.glossary))
            if approved:
                try:
                    approve(ROOT / "data" / "memory.sqlite", result.source, result.target, item.original, text)
                except (OSError, sqlite3.Error) as error:
                    messagebox.showerror("Pamięć tłumaczeń", str(error), parent=dialog)
                    return
            item.translation, item.notes, item.approved = text, item.source_notes + notes, approved
            item.failed = False
            dialog.destroy()
            self.show()
            self.fragments.selection_set(index)
            self.fragments.see(index)
            self.show_fragment()

        ttk.Button(bar, text="Zapisz w wyniku", command=lambda: save(False)).pack(side="left")
        ttk.Button(bar, text="Zatwierdź i zapamiętaj", command=lambda: save(True)).pack(side="left", padx=6)

    @staticmethod
    def format_segments(result, field):
        return Application.format_items(result.segments, field, "Pozycja" if result.office_digest else "Strona")

    @staticmethod
    def format_items(items, field, location):
        output = []
        previous = None
        for item in items:
            if item.page != previous:
                output.append(f"{location} {item.page}")
                previous = item.page
            if field == "translation" and item.failed:
                output.append("[Brak tłumaczenia fragmentu]")
            else:
                output.append(getattr(item, field))
        return "\n\n".join(output)

    def export(self):
        source = self.selected()
        result = self.results.get(source) if source != self.active else None
        if not result:
            return
        extension = source.suffix.lower()
        formats = [("Tekst", "*.txt"), ("PDF tekstowy", "*.pdf"), ("Raport kontroli", "*.csv")]
        if extension in TYPES:
            formats.insert(0, ("Kopia Office", "*" + extension))
        name = filedialog.asksaveasfilename(
            defaultextension=extension if extension in TYPES else ".txt", filetypes=formats,
        )
        if not name:
            return
        try:
            path = Path(name)
            if path.suffix.lower() in TYPES:
                write_office(source, path, result.segments, result.office_digest)
            elif path.suffix.lower() == ".pdf":
                write_pdf(path, result)
            elif path.suffix.lower() == ".csv":
                write_report(path, result)
            else:
                path.write_text(self.format_segments(result, "translation"), encoding="utf-8")
        except (OSError, ValueError, BadZipFile) as error:
            messagebox.showerror("Eksport", str(error))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--gui-smoke-test":
        from desktop_smoke import drop_pdf

        try:
            app = Application()
            try:
                width, height = app.minsize()
                app.geometry(f"{width}x{height}")
                app.update()
                drop_pdf(app, ROOT / "fixture.pdf")
                app.update_idletasks()
                for name in ("start_button", "stop_button", "progress", "export_button",
                             "listbox", "fragments", "original", "translation"):
                    widget = getattr(app, name)
                    assert widget.winfo_ismapped(), (
                        f"Control not visible at {app.winfo_geometry()}: {name} "
                        f"[{widget.winfo_geometry()}, container {widget.master.winfo_geometry()}]"
                    )
            finally:
                app.destroy()
        except Exception:
            (ROOT / "gui-smoke-error.txt").write_text(traceback.format_exc(), encoding="utf-8")
            raise SystemExit(1)
        return
    with local_runtime(ROOT) as parallelism:
        if len(sys.argv) > 1 and sys.argv[1] == "--translate-smoke-test":
            status = ROOT / "smoke.json"
            try:
                from desktop_smoke import translate_pdf

                result, interface = translate_pdf(Application(parallelism), ROOT / "fixture.pdf")
                translations = [item.translation for item in result.segments]
                issues = [note for item in result.segments for note in item.notes if note not in item.source_notes]
                assert any(item.source_notes for item in result.segments if item.page == 3), "OCR review status missing"
                assert {item.page for item in result.segments} == {1, 2, 3} and not result.missing and not issues, (translations, result.missing, issues)
                assert any("pomp" in value.casefold() for value in translations), translations
                cached = translate_file(ROOT / "fixture.pdf", "en", "pl", "translategemma:4b",
                                        ROOT / "data" / "memory.sqlite", lambda _: None, lambda: False,
                                        ocr=True, parallelism=parallelism)
                assert cached.hits == len(result.segments) and cached.segments == result.segments, cached
                checks = {}
                glossary = coating_terms("en", "pl", ())
                examples = (
                    ("Dry film thickness: 5.25 mils. Appearance: (Gloss).",
                     (("grubość suchej powłoki", "5.25 mils", "(połysk)"),
                      ("grubość suchej warstwy", "5.25 mils", "(połysk)"))),
                    ("Use zinc-rich primers on steel.",
                     (("wysokocynkow",), ("bogat", "w cynk"), ("wysok", "zawartoś", "cynku"))),
                )
                for original, alternatives in examples:
                    text, notes = translate_checked(original, "en", "pl", "translategemma:4b",
                                                    relevant_terms(original, glossary))
                    normalized = text.casefold()
                    assert "mied" not in normalized and any(
                        all(value in normalized for value in expected) for expected in alternatives
                    ), (original, text, notes)
                    checks[original] = text
                write_pdf(ROOT / "smoke-export.pdf", result)
                write_report(ROOT / "smoke-report.csv", result)
                for extension in TYPES:
                    source_file = ROOT / ("fixture" + extension)
                    office_result = translate_file(
                        source_file, "en", "pl", "translategemma:4b",
                        ROOT / "data" / "memory.sqlite", lambda _: None, lambda: False,
                    )
                    write_office(source_file, ROOT / ("smoke-export" + extension),
                                 office_result.segments, office_result.office_digest)
                status.write_text(json.dumps({"text": translations, "read_seconds": result.read_seconds,
                                              "ocr_seconds": result.ocr_seconds,
                                              "translation_seconds": result.translation_seconds,
                                              "model_workers": parallelism,
                                              "memory_hits": result.hits,
                                              "memory_replay_seconds": cached.translation_seconds,
                                              "memory_replay_hits": cached.hits,
                                              "interface": interface,
                                              "coating_checks": checks},
                                             ensure_ascii=False), encoding="utf-8")
            except Exception as error:
                status.write_text(json.dumps({"error": str(error)}), encoding="utf-8")
                raise SystemExit(1) from error
            return
        Application(parallelism).mainloop()


if __name__ == "__main__":
    main()
