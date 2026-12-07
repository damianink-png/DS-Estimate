"""Desktop entry point for the technical document translator."""
import json
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from engine import translate_file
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
        self.status = tk.StringVar(value="Dodaj PDF lub TXT i wybierz lokalny model.")
        self.source, self.target = tk.StringVar(value="en"), tk.StringVar(value="pl")
        self.models = {}
        self.model = tk.StringVar()
        self.ocr = tk.BooleanVar(value=True)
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
        ttk.Button(bar, text="Eksport TXT", command=self.export).pack(side="right")
        workspace = tk.PanedWindow(self, bg=BG, sashwidth=7)
        workspace.pack(fill="both", expand=True, padx=16)
        sidebar = tk.Frame(workspace, bg=PANEL)
        workspace.add(sidebar, minsize=160, width=220)
        tk.Label(sidebar, text="Dokumenty", bg=PANEL, fg=ACCENT).pack(anchor="w", padx=9, pady=8)
        self.listbox = tk.Listbox(sidebar, bg=PANEL, fg=TEXT, borderwidth=0, exportselection=False)
        self.listbox.pack(fill="both", expand=True, padx=8)
        self.listbox.bind("<<ListboxSelect>>", lambda _: self.show())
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
        for name in filedialog.askopenfilenames(filetypes=[("Dokumenty", "*.pdf *.txt")]):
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
        ocr = self.ocr.get()
        def run():
            try:
                result = translate_file(path, source, target, model, ROOT / "data" / "memory.sqlite",
                                        lambda detail: self.events.put(("status", detail)),
                                        self.cancelled.is_set, digest, ocr)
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

    def show(self):
        result = self.results.get(self.selected())
        if not result:
            for widget in (self.original, self.translation, self.findings):
                self.fill(widget, "")
            return
        pairs, missing, read_time, ocr_time, translation_time, hits = result
        self.fill(self.original, self.format_pairs(pairs, 1))
        self.fill(self.translation, self.format_pairs(pairs, 2))
        notes = [f"Strona {page} — źródło: {', '.join(issue[0])} | wynik: {', '.join(issue[1])}"
                 for page, _, _, issue in pairs if issue]
        notes.extend(f"Strona {page} — brak tekstu, wymagane OCR." for page in missing)
        self.fill(self.findings, "\n".join(notes) or "Nie wykryto różnic w sprawdzanych wartościach.")
        self.status.set(f"Odczyt {read_time:.2f} s   ·   OCR {ocr_time:.2f} s   ·   Tłumaczenie {translation_time:.2f} s   ·   Z pamięci {hits}/{len(pairs)}")

    @staticmethod
    def format_pairs(pairs, column):
        output = []
        previous = None
        for pair in pairs:
            if pair[0] != previous:
                output.append(f"Strona {pair[0]}")
                previous = pair[0]
            output.append(pair[column])
        return "\n\n".join(output)

    def export(self):
        result = self.results.get(self.selected())
        if not result:
            return
        name = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Tekst", "*.txt")])
        if name:
            try:
                Path(name).write_text(self.format_pairs(result[0], 2), encoding="utf-8")
            except OSError as error:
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
                pairs, missing, read, ocr, elapsed, hits = result
                translations = [pair[2] for pair in pairs]
                issues = [pair[3] for pair in pairs if pair[3]]
                assert {pair[0] for pair in pairs} == {1, 2, 3} and not missing and not issues, (translations, missing, issues)
                assert any("pomp" in value.casefold() for value in translations), translations
                status.write_text(json.dumps({"text": translations, "read_seconds": read,
                                              "ocr_seconds": ocr, "translation_seconds": elapsed}, ensure_ascii=False), encoding="utf-8")
            except Exception as error:
                status.write_text(json.dumps({"error": str(error)}), encoding="utf-8")
                raise SystemExit(1) from error
            return
        Application().mainloop()


if __name__ == "__main__":
    main()
