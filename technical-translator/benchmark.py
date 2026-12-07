"""Small reproducible CPU comparison. Results cover these fixtures only."""
import json
import os
import re
import time

import engine

CASES = (
    ("en", "pl", "Replace the damaged pump. Clearance: 12.5 mm. ISO 2768.", r"wymień|zastąp"),
    ("de", "pl", "Ersetzen Sie die defekte Pumpe. Toleranz: ±0.1 mm.", r"wymień|zastąp"),
    ("pl", "en", "Wymień uszkodzoną pompę. Luz: 12.5 mm. ISO 2768.", r"\breplace\b|\bexchange\b"),
    ("pl", "de", "Wymień uszkodzoną pompę. Tolerancja: ±0.1 mm.", r"ersetzen|tauschen|wechseln"),
)


def main():
    engine.LOCAL = "http://" + os.environ["OLLAMA_HOST"]
    report = {}
    for model in ("translategemma:4b", "qwen2.5:1.5b"):
        # Load the model before timing inference.
        engine.request("/api/generate", {"model": model, "keep_alive": "5m"})
        results = []
        for source, target, original, action in CASES:
            started = time.monotonic()
            output = engine.translate_segment(original, source, target, model)
            seconds = round(time.monotonic() - started, 2)
            results.append({
                "pair": f"{source}-{target}", "seconds": seconds, "output": output,
                "action_keyword": bool(re.search(action, output, re.I)),
                "technical_values": not bool(engine.checks(original, output)),
            })
        engine.request("/api/generate", {"model": model, "keep_alive": 0})
        report[model] = results
    with open("benchmark.json", "w", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
