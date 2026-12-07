"""Desktop entry point for the technical document translator."""
import csv
import json
import queue
import sqlite3
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from zipfile import BadZipFile

from engine import approve, translate_checked, translate_file
from export import write_pdf, write_report
from office import TYPES, write_office
from quality import coating_terms, findings, load_glossary, relevant_terms
from runtime import local_runtime, models

ROOT = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
BG, PANEL, TEXT, ACCENT = "#111921", "#202e3a", "#e7eef5", "#75e0bd"


class Application(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("DS Lingua")
        self.geometry("1200x720")
        self.minsize(840, 480)
        self.configure(background=BG)
        self.files = []
        self.results = {}
        self.events = queue.Queue()
        self.cancelled = threading.Event()
        self.status = tk.StringVar(value="Dodaj PDF, TXT, DOCX lub XLSX i wybierz lokalny model.")
        self.source, self.target = tk.StringVar(value="en"), tk.StringVar(value="pl")
        self.models = {}
        self.model = tk.StringVar()
        self.ocr = tk.BooleanVar(value=True)
        self.drawing = tk.BooleanVar(value=False)
        self.retry = tk.BooleanVar(value=True)
        self.working = False
        self.build()
        self.load_models()
        self.after(80, self.drain)

    def build(self):
        bar = tk.Frame(self, bg=BG, padx=16, pady=14)
        bar.pack(fill="x")
        tk.Label(bar, text="DS Lingua", bg=BG, fg=ACCENT, font=("Segoe UI", 19, "bold")).pack(side="left", padx=(0, 20))
        ttk.Button(bar, text="Dodaj dokument", command=self.add).pack(side="left")
        for variable in (self.source, self.target):
            ttk.Combobox(bar, textvariable=variable, values=("pl", "en", "de"),
                         state="readonly", width=4).pack(side="left", padx=4)
        self.model_box = ttk.Combobox(bar, textvariable=self.model, state="readonly", width=23)
        self.model_box.pack(side="left", padx=4)
        self.refresh = ttk.Button(bar, text="Wczytaj modele", command=self.load_models)
        self.refresh.pack(side="left")
        ttk.Checkbutton(bar, text="OCR skanów", variable=self.ocr).pack(side="left", padx=4)
        self.start_button = ttk.Button(bar, text="Tłumacz", command=self.start_translation)
        self.start_button.pack(side="left", padx=6)
        ttk.Button(bar, text="Przerwij", command=self.cancelled.set).pack(side="left")
        actions = tk.Frame(self, bg=BG, padx=16, pady=5)
        actions.pack(fill="x")
        ttk.Checkbutton(actions, text="Ponów podejrzane polecenia", variable=self.retry).pack(side="left")
        ttk.Checkbutton(actions, text="Rysunek techniczny", variable=self.drawing).pack(side="left", padx=8)
        ttk.Button(actions, text="Importuj słownik CSV", command=self.import_glossary).pack(side="left", padx=8)
        ttk.Button(actions, text="Eksport", command=self.export).pack(side="right")
        workspace = tk.PanedWindow(self, bg=BG, sashwidth=7)
        workspace.pack(fill="both", expand=True, padx=16)
        sidebar = tk.Frame(workspace, bg=PANEL)
        workspace.add(sidebar, minsize=160, width=220)
        tk.Label(sidebar, text="Dokumenty", bg=PANEL, fg=ACCENT).pack(anchor="w", padx=9, pady=8)
        self.listbox = tk.Listbox(sidebar, bg=PANEL, fg=TEXT, borderwidth=0, exportselection=False)
        self.listbox.pack(fill="both", expand=True, padx=8)
        self.listbox.bind("<<ListboxSelect>>", lambda _: self.show())
        tk.Label(sidebar, text="Fragmenty · ! do sprawdzenia", bg=PANEL, fg=ACCENT).pack(anchor="w", padx=9, pady=6)
        self.fragments = tk.Listbox(sidebar, bg=PANEL, fg=TEXT, borderwidth=0, exportselection=False, height=8)
        self.fragments.pack(fill="both", expand=True, padx=8)
        self.fragments.bind("<<ListboxSelect>>", self.show_fragment)
        self.fragments.bind("<Double-1>", lambda _: self.edit())
        ttk.Button(sidebar, text="Popraw fragment", command=self.edit).pack(fill="x", padx=8, pady=6)
        ttk.Button(sidebar, text="Pokaż cały dokument", command=self.show).pack(fill="x", padx=8)
        self.original = self.reader(workspace, "Oryginał")
        self.translation = self.reader(workspace, "Tłumaczenie")
        self.findings = tk.Text(self, height=5, bg=PANEL, fg=TEXT, wrap="word", borderwidth=0)
        self.findings.pack(fill="x", padx=16, pady=(8, 0))
        self.fill(self.findings, "Kontrola wymiarów i oznaczeń")
        tk.Label(self, textvariable=self.status, bg=BG, fg=TEXT, anchor="w", padx=16, pady=9).pack(fill="x")

    def reader(self, workspace, title):
        panel = tk.Frame(workspace, bg=PANEL)
        workspace.add(panel, minsize=250, stretch="always")
        tk.Label(panel, text=title, bg=PANEL, fg=ACCENT, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=10, pady=8)
        text = tk.Text(panel, bg=PANEL, fg=TEXT, wrap="word", padx=10, pady=8,
                       borderwidth=0, state="disabled", font=("Segoe UI", 11))
        scroll = ttk.Scrollbar(panel, command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        text.pack(fill="both", expand=True)
        return text

    def add(self):
        for name in filedialog.askopenfilenames(filetypes=[("Dokumenty", "*.pdf *.txt *.docx *.xlsx")]):
            path = Path(name)
            if path not in self.files:
                self.files.append(path)
                self.listbox.insert("end", path.name)
        if self.files and not self.listbox.curselection():
            self.listbox.selection_set(0)
            self.show()

    def selected(self):
        selection = self.listbox.curselection()
        return self.files[selection[0]] if selection else None

    def load_models(self):
        self.refresh.configure(state="disabled")
        def run():
            try:
                self.events.put(("models", models()))
            except OSError as error:
                self.events.put(("model_error", str(error)))
        threading.Thread(target=run, daemon=True).start()

    def start_translation(self):
        path, model = self.selected(), self.model.get()
        if self.working:
            return
        if not path or not model:
            self.status.set("Wybierz dokument i wczytany model Ollama.")
            return
        self.working = True
        self.start_button.configure(state="disabled")
        self.cancelled.clear()
        source, target = self.source.get(), self.target.get()
        digest = self.models.get(model)
        ocr, retry, drawing = self.ocr.get(), self.retry.get(), self.drawing.get()

        def run():
            try:
                glossary = load_glossary(ROOT / "data" / "glossary.csv", source, target)
                result = translate_file(path, source, target, model, ROOT / "data" / "memory.sqlite",
                                        lambda detail: self.events.put(("status", detail)),
                                        self.cancelled.is_set, digest, ocr, glossary, retry, drawing)
                self.events.put(("result", (path, result)))
            except Exception as error:
                self.events.put(("error", str(error)))
        threading.Thread(target=run, daemon=True).start()

    def drain(self):
        while not self.events.empty():
            kind, data = self.events.get_nowait()
            if kind == "status":
                self.status.set(data)
            elif kind in ("models", "model_error"):
                self.refresh.configure(state="normal")
                if kind == "models":
                    self.models = {item["name"]: item.get("digest") for item in data
                                   if not item["name"].endswith(":cloud") and not item.get("remote_host")}
                    self.model_box.configure(values=list(self.models))
                    self.model.set("translategemma:4b" if "translategemma:4b" in self.models
                                   else next(iter(self.models), ""))
                    self.status.set(f"Modele lokalne: {len(self.models)}")
                else:
                    self.status.set("Brak połączenia z lokalną Ollamą. Sprawdź data/ollama.log.")
            else:
                self.working = False
                self.start_button.configure(state="normal")
                if kind == "error":
                    self.status.set("Tłumaczenie zakończyło się błędem.")
                    messagebox.showerror("DS Lingua", data)
                else:
                    path, result = data
                    if result:
                        self.results[path] = result
                        self.show()
                    else:
                        self.status.set("Przerwano po bieżącym fragmencie.")
        self.after(80, self.drain)

    @staticmethod
    def fill(widget, text):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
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
            self.status.set(f"Zapisano słownik · {len(rows)} pozycji.")
        except (OSError, ValueError, csv.Error) as error:
            messagebox.showerror("Słownik", str(error))

    def show(self):
        self.fragments.delete(0, "end")
        result = self.results.get(self.selected())
        if not result:
            for widget in (self.original, self.translation, self.findings):
                self.fill(widget, "")
            return
        location = "Pozycja" if result.office_digest else "Strona"
        for index, item in enumerate(result.segments, 1):
            marker = "×" if item.failed else "✓" if item.approved else "!" if item.notes else " "
            self.fragments.insert("end", f"{marker}  {location} {item.page} · fragment {index}")
        self.fill(self.original, self.format_segments(result, "original"))
        self.fill(self.translation, self.format_segments(result, "translation"))
        notes = [f"Fragment {index} · {location.lower()} {item.page} · {note}"
                 for index, item in enumerate(result.segments, 1) for note in item.notes]
        notes.extend(f"Strona {page} — brak tekstu, wymagane OCR." for page in result.missing)
        if result.office_digest:
            notes.append("Kopia Office tłumaczy proste akapity i komórki tekstowe. Pola i złożone fragmenty pomija.")
        self.fill(self.findings, "\n".join(notes) or "Kontrola automatyczna nie zgłosiła uwag.")
        self.status.set(
            f"Odczyt {result.read_seconds:.2f} s   ·   OCR {result.ocr_seconds:.2f} s   ·   "
            f"Tłumaczenie {result.translation_seconds:.2f} s   ·   Z pamięci {result.hits}/{len(result.segments)}"
        )

    def selected_fragment(self):
        result = self.results.get(self.selected())
        selection = self.fragments.curselection()
        if result and selection:
            return result, selection[0]
        return None, None

    def show_fragment(self, _event=None):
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
            self.status.set("Wybierz fragment z listy po lewej.")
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
        output = []
        previous = None
        for item in result.segments:
            if item.page != previous:
                location = "Pozycja" if result.office_digest else "Strona"
                output.append(f"{location} {item.page}")
                previous = item.page
            if field == "translation" and item.failed:
                output.append("[Brak tłumaczenia fragmentu]")
            else:
                output.append(getattr(item, field))
        return "\n\n".join(output)

    def export(self):
        result = self.results.get(self.selected())
        if not result:
            return
        source = self.selected()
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
        app = Application()
        app.after(500, app.destroy)
        app.mainloop()
        return
    with local_runtime(ROOT):
        if len(sys.argv) > 1 and sys.argv[1] == "--translate-smoke-test":
            status = ROOT / "smoke.json"
            try:
                available = models()
                assert any(item["name"] == "translategemma:4b" for item in available)
                result = translate_file(ROOT / "fixture.pdf", "en", "pl", "translategemma:4b",
                                        ROOT / "data" / "memory.sqlite", lambda _: None, lambda: False, ocr=True)
                translations = [item.translation for item in result.segments]
                issues = [note for item in result.segments for note in item.notes if note not in item.source_notes]
                assert any(item.source_notes for item in result.segments if item.page == 3), "OCR review status missing"
                assert {item.page for item in result.segments} == {1, 2, 3} and not result.missing and not issues, (translations, result.missing, issues)
                assert any("pomp" in value.casefold() for value in translations), translations
                checks = {}
                glossary = coating_terms("en", "pl", ())
                examples = (
                    ("Dry film thickness: 5.25 mils. Appearance: (Gloss).",
                     ("grubość suchej powłoki", "5.25 mils", "(połysk)")),
                    ("Use zinc-rich primers on steel.", ("wysokocynkow",)),
                )
                for original, expected in examples:
                    text, notes = translate_checked(original, "en", "pl", "translategemma:4b",
                                                    relevant_terms(original, glossary))
                    assert all(value in text.casefold() for value in expected), (original, text, notes)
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
                                              "coating_checks": checks},
                                             ensure_ascii=False), encoding="utf-8")
            except Exception as error:
                status.write_text(json.dumps({"error": str(error)}), encoding="utf-8")
                raise SystemExit(1) from error
            return
        Application().mainloop()


if __name__ == "__main__":
    main()
