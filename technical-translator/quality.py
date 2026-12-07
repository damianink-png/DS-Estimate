"""Conservative checks used to flag technical translation fragments for review."""

import csv
import re

LANGUAGES = {"pl": "Polish", "en": "English", "de": "German"}
VALUES = re.compile(
    r"\b(?:ISO|EN|DIN|IEC|ASTM)\s+(?:(?:ISO|EN|IEC)\s+)?\d+(?:[-–:]\d+)*"
    r"|\b(?:[A-Z]{1,6}\d[A-Z0-9]*(?:[-./][A-Z0-9]+)*|\d[A-Z][A-Za-z]?\d[A-Z0-9]*)\b"
    r"|[⌀Ø±+−-]?[ \u00a0]*\d+(?:[.,]\d+)*(?:[ \u00a0]*(?:MPa|kPa|Pa|mm|cm|μm|µm|kg|kN|Hz|rpm|bar|°C|kW|Nm|N·m|m|N|W|V|A|%)(?!\w))?"
)
SIGNALS = {
    "zakaz lub negacja": {
        "pl": r"nie|zabrania się|zakaz",
        "en": r"not|never|no|cannot|mustn't|don't|prohibited",
        "de": r"nicht|niemals|kein\w*|verboten",
    },
    "obowiązek": {
        "pl": r"należy|musi|muszą|obowiązkowo|wymagane",
        "en": r"must|shall|required",
        "de": r"muss|müssen|zwingend|vorgeschrieben",
    },
    "zalecenie": {
        "pl": r"zaleca się|powinien|powinna|powinno|powinny",
        "en": r"should|recommended",
        "de": r"sollte\w*|empfohlen",
    },
    "wymiana elementu": {
        "pl": r"wymian\w*|zastąp\w*|wymień(?=[^.!?\n]{0,80}\b(?:pomp\w*|filtr\w*|uszczelk\w*|łożysk\w*|śrub\w*|zawór|element\w*)\b)",
        "en": r"replac\w*|swap\w*|chang\w*",
        "de": r"ersetz\w*|tausch\w*|wechsel\w*|austausch\w*|auswechsel\w*",
    },
    "dokręcenie": {
        "pl": r"dokrę\w*",
        "en": r"tighten\w*|torque",
        "de": r"anzieh\w*|festzieh\w*|zieh\w*[^.!?\n]{0,80}\bfest",
    },
    "odłączenie": {
        "pl": r"odłącz\w*",
        "en": r"disconnect\w*|unplug\w*",
        "de": r"trenn\w*|abklemm\w*|absteck\w*",
    },
}


def load_glossary(path, source, target):
    """Read the selected language pair from a UTF-8 CSV glossary."""
    if not path.exists():
        return ()
    terms = {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not {"source_language", "target_language", "source", "target"}.issubset(reader.fieldnames or ()):
            raise ValueError("Słownik wymaga kolumn source_language,target_language,source,target.")
        for row in reader:
            values = [(row.get(key) or "").strip() for key in ("source_language", "target_language", "source", "target")]
            src, dst, original, translation = values
            if (src, dst) != (source, target):
                continue
            if not original or not translation or (original.casefold() in terms and terms[original.casefold()] != translation):
                raise ValueError(f"Pusta lub sprzeczna pozycja słownika w wierszu {reader.line_num}.")
            terms[original.casefold()] = translation
    return tuple(sorted(terms.items()))


def contains(text, phrase):
    return bool(re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text, re.IGNORECASE))


def relevant_terms(text, glossary):
    return tuple((source, target) for source, target in glossary if contains(text, source))


def protect_terms(text, terms):
    """Replace glossary phrases with unique, reversible markers for one inference."""
    replacements = {}
    if not terms:
        return text, replacements
    preferred = dict(terms)
    phrases = sorted(preferred, key=len, reverse=True)
    pattern = r"(?<!\w)(?:" + "|".join(re.escape(term) for term in phrases) + r")(?!\w)"
    sequence = 0

    def replace(match):
        nonlocal sequence
        while True:
            sequence += 1
            marker = f"⟦LINGUA{sequence:03d}⟧"
            if marker not in text:
                break
        replacements[marker] = preferred[match[0].casefold()]
        return marker

    return re.sub(pattern, replace, text, flags=re.IGNORECASE), replacements


def restore_terms(text, replacements):
    if any(text.count(marker) != 1 for marker in replacements):
        return None
    for marker, target in replacements.items():
        text = text.replace(marker, target, 1)
    return text


def normalized_value(value):
    return re.sub(r"\s+", "", value).replace(",", ".").replace("−", "-")


def restore_numeric_notation(source, translated):
    originals = [match[0].strip() for match in VALUES.finditer(source)]
    matches = list(VALUES.finditer(translated))
    if list(map(normalized_value, originals)) != [normalized_value(match[0]) for match in matches]:
        return translated
    for original, match in reversed(list(zip(originals, matches, strict=True))):
        leading = len(match[0]) - len(match[0].lstrip())
        translated = translated[:match.start() + leading] + original + translated[match.end():]
    return translated


def checks(source, target):
    expected = [match[0].strip() for match in VALUES.finditer(source)]
    actual = [match[0].strip() for match in VALUES.finditer(target)]
    return (expected, actual) if expected != actual else None


def findings(source, translated, src, dst, terms=()):
    notes = []
    values = checks(source, translated)
    if values:
        expected, actual = values
        notes.append(f"Wartości lub kolejność · źródło: {', '.join(expected)} · wynik: {', '.join(actual)}")
    if len(source.strip()) > 20 and source.strip().casefold() == translated.strip().casefold():
        notes.append("Fragment pozostał w języku źródłowym lub zawiera wyłącznie nazwy własne.")
    boundary = re.compile(r"(?<=[.!?])\s+(?=[^\W\d_])", re.UNICODE)
    original_sentences = boundary.split(source.strip())
    translated_sentences = boundary.split(translated.strip())
    if len(original_sentences) != len(translated_sentences):
        original_sentences, translated_sentences = [source], [translated]
    for name, patterns in SIGNALS.items():
        counts = [
            [len(re.findall(r"\b(?:" + patterns[language] + r")\b", sentence, re.IGNORECASE))
             for sentence in sentences]
            for sentences, language in ((original_sentences, src), (translated_sentences, dst))
        ]
        if counts[0] != counts[1]:
            notes.append(f"Sprawdź, czy zachowano sens polecenia · {name}.")
    for original, preferred in terms:
        if not contains(translated, preferred):
            notes.append(f"Sprawdź termin ze słownika · {original} → {preferred}.")
    return tuple(notes)


def instruction_retry(text, source, notes):
    """Disambiguate a maintenance imperative before a second TranslateGemma call."""
    if source != "pl" or not any("wymiana elementu" in note for note in notes):
        return text
    pattern = r"(^|[.!?\n][ \t]*)(Wymień|wymień)(?=[^.!?\n]{0,80}\b(?:pomp\w*|filtr\w*|uszczelk\w*|łożysk\w*|śrub\w*|zawór|element\w*)\b)"
    if re.search(r"\b(?:przykład\w*|rodzaj\w*|typy|przyczyn\w*|nazwy|wykaz)\b", text, re.IGNORECASE):
        return text
    return re.sub(pattern, lambda match: match[1] + ("Zastąp" if match[2][0].isupper() else "zastąp"), text)
