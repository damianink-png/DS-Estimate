"""CPU benchmark of unreviewed output and the application quality checks."""
import json
import os
import re
import time

import engine
from quality import findings

CASES = (
    ("en", "pl", "Replace the damaged pump. Clearance: 12.5 mm. ISO 2768.", r"wymień|zastąp"),
    ("de", "pl", "Ersetzen Sie den beschädigten Filter. Toleranz: ±0.1 mm.", r"wymień|zastąp"),
    ("pl", "en", "Wymień uszkodzoną pompę. Luz: 12.5 mm. ISO 2768.", r"\breplace\b|\bexchange\b"),
    ("pl", "de", "Wymień uszkodzony filtr. Tolerancja: ±0.1 mm.", r"ersetz|tausch|wechsel"),
    ("en", "pl", "Do not switch on the machine. Tighten the bolt to 25 N·m.", r"\bnie\b"),
    ("pl", "en", "Nie uruchamiaj maszyny. Dokręć śrubę momentem 25 N·m.", r"\bnot\b|\bnever\b"),
    ("de", "pl", "Der Bediener muss die Stromversorgung trennen. EN 60204-1.", r"musi|należy"),
    ("pl", "de", "Zaleca się wymianę filtra po 100 h. Materiał S355.", r"sollte|empfohlen"),
)


def score(source, target, original, action, output, notes, seconds):
    return {
        "pair": f"{source}-{target}", "seconds": round(seconds, 2),
        "source": original, "output": output, "pattern_ok": bool(re.search(action, output, re.I)),
        "notes": notes,
    }


def run_case(model, case):
    source, target, original, action = case
    started = time.monotonic()
    try:
        initial = engine.translate_segment(original, source, target, model)
    except (OSError, ValueError) as error:
        return {"source": original, "pair": f"{source}-{target}", "error": str(error)}
    raw = score(*case, initial, findings(original, initial, source, target), time.monotonic() - started)
    output, notes = engine.translate_checked(original, source, target, model, initial=initial)
    checked = score(*case, output, notes, time.monotonic() - started)
    return {"raw": raw, "checked": checked}


def main():
    engine.LOCAL = "http://" + os.environ["OLLAMA_HOST"]
    report = {}
    available = {item["name"] for item in engine.request("/api/tags")["models"]}
    for model in ("translategemma:4b", "qwen3:4b"):
        if model not in available:
            report[model] = [{"error": "Model unavailable"}]
            continue
        engine.request("/api/generate", {"model": model, "keep_alive": "5m"})
        results = report[model] = []
        for case in CASES:
            result = run_case(model, case)
            print(model, json.dumps(result, ensure_ascii=True), flush=True)
            results.append(result)
            with open("benchmark.json", "w", encoding="utf-8") as file:
                json.dump(report, file, ensure_ascii=False, indent=2)
        engine.request("/api/generate", {"model": model, "keep_alive": 0})


if __name__ == "__main__":
    main()
