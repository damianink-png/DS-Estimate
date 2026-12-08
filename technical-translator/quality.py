"""Conservative checks used to flag technical translation fragments for review."""

import csv
import re

LANGUAGES = {"pl": "Polish", "en": "English", "de": "German"}
NUMBER = r"\d+(?:[.,]\d+)*(?:[ \t]+\d+/\d+|/\d+)?"
UNIT_FORMS = {
    "mil": r"mils?|tysięczn\w*[ \t]+cal\w*",
    "in": r'in(?:ch(?:es)?)?|cal(?:a|e|i|ów|em|ach)?|Zoll|["″]',
    "ft-lb": r"ft[ .·-]*lbs?\.?|funt\w*[ -]+stop\w*|lb[ .·-]*ft",
    "ft": r"ft|feet|foot|stóp|stopy|['′]",
    "um": r"µm|μm|um|microns?|mikron\w*",
    "mm": r"mm|millimet(?:er|re)s?|milimetr\w*",
    "cm": r"cm|centimet(?:er|re)s?|centymetr\w*",
    "Nm": r"N[ ·⋅-]?[ \t]*m|newton[ -]?met(?:er|re)s?",
    "C": r"°[ \t]*C|degrees?[ \t]+C|stopni[ \t]+C",
    "F": r"°[ \t]*F|degrees?[ \t]+F|stopni[ \t]+F",
    "%": r"%|percent|procent\w*",
    "unit": r"MPa|kPa|Pa|kg|kN|Hz|rpm|bar|kW|ksi|psi|lbs?|m|N|W|V|A|°",
}
UNITS = re.compile("|".join(f"(?P<u{i}>{pattern})" for i, pattern in enumerate(UNIT_FORMS.values())), re.IGNORECASE)
MEASURE = re.compile(
    r"(?<![\w.,])(?P<symbol>[⌀Ø±+−-])?[ \t]*(?P<number>" + NUMBER + r")[ \t]*(?P<unit>"
    + "|".join(UNIT_FORMS.values()) + r")(?![\w])",
    re.IGNORECASE,
)
CODE = re.compile(
    r"\bSa[ \t]*2[ \t]*[½%](?!\w)|"
    r"\b(?:(?:ISO|EN|DIN|IEC|ASTM|AASHTO|SSPC[ -]SP|NACE[ \t]+No\.?|MPI)[ \t]+(?:ISO[ \t]+)?[A-Z]?[ \t]*\d+(?:[-–:]\d+)*"
    r"|Sa[ \t]*(?:2[ \t]+1/2|[123])|[A-Z]{1,6}\d[A-Z0-9]*(?:[-./][A-Z0-9]+)*)\b"
)
VALUES = re.compile(
    CODE.pattern + "|" + MEASURE.pattern + r"|[⌀Ø±+−-]?[ \t]*" + NUMBER,
    re.IGNORECASE,
)
COATING_TERMS = (
    ("zinc-rich primers", "grunty wysokocynkowe"),
    ("zinc-rich primer", "grunt wysokocynkowy"),
    ("dry film thickness", "grubość suchej powłoki"),
    ("(gloss)", "(połysk)"),
    ("(semigloss)", "(półpołysk)"),
    ("(semi gloss)", "(półpołysk)"),
    ("do not paint the sealing face", "nie malować powierzchni uszczelniającej"),
    ("do not overtighten", "nie dokręcać nadmiernie"),
)
FINISHES = re.compile(
    r"\((?:gloss|flat|semi[ -]?gloss|eggshell|satin|velvet)\)", re.IGNORECASE,
)
POLISH_FINISHES = re.compile(
    r"\((?:połysk|błyszcz\w*|połyskliw\w*|mat\w*|półmat\w*|półpołysk|satyn\w*)\)", re.IGNORECASE,
)
MPI_ROW = re.compile(r"\bMPI[ \t]+(?:EXT|REX|INT|RIN)[ \t]+[A-Z0-9.]+-G\d+(?:/\d+)?\b", re.I)
FINISH_TRANSLATIONS = {
    "(gloss)": "(połysk)",
    "(semigloss)": "(półpołysk)",
    "(semi gloss)": "(półpołysk)",
    "(semi-gloss)": "(półpołysk)",
}
COPPER_PRIMER = re.compile(
    r"\b(?P<noun>farba|farby|farbę|farbą|farb|grunt|gruntu|gruntów|grunty|podkład|podkładu|podkładów|podkłady|primer(?:a|y|ów)?)[ \t]+na bazie miedzi\b",
    re.IGNORECASE,
)
ZINC_FORMS = {
    "farba": "grunt wysokocynkowy", "farby": "grunty wysokocynkowe",
    "farbę": "grunt wysokocynkowy", "farbą": "gruntem wysokocynkowym",
    "farb": "gruntów wysokocynkowych", "grunt": "grunt wysokocynkowy",
    "gruntu": "gruntu wysokocynkowego", "gruntów": "gruntów wysokocynkowych",
    "grunty": "grunty wysokocynkowe", "podkład": "podkład wysokocynkowy",
    "podkładu": "podkładu wysokocynkowego", "podkładów": "podkładów wysokocynkowych",
    "podkłady": "podkłady wysokocynkowe",
    "primer": "grunt wysokocynkowy", "primera": "gruntu wysokocynkowego",
    "primery": "grunty wysokocynkowe", "primerów": "gruntów wysokocynkowych",
}
OCR_REVIEW = "Tekst z OCR · porównaj wymiary, znaki i oznaczenia z obrazem źródłowym."
OCR_SYMBOLS = re.compile(r"@(?=\s*\d)|\bSa[ \t]*2[ \t]*%|(?<=\d)[ \t]+\+[ \t]*\d", re.IGNORECASE)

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
        "en": r"tighten\w*|torque(?=[ \t]+(?:bolts?|screws?|nuts?)\b)",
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


def phrase_pattern(phrase):
    return r"\s+".join(re.escape(word) for word in phrase.split())


def contains(text, phrase):
    return bool(re.search(r"(?<!\w)" + phrase_pattern(phrase) + r"(?!\w)", text, re.IGNORECASE))


def relevant_terms(text, glossary):
    return tuple((source, target) for source, target in glossary if contains(text, source))


def protect_terms(text, terms, measurements=False):
    """Lock glossary phrases and selected technical notation for one inference."""
    replacements = {}
    preferred = {" ".join(term.casefold().split()): target for term, target in terms}
    phrases = sorted(preferred, key=len, reverse=True)
    expressions = [r"(?<!\w)(?:" + "|".join(phrase_pattern(term) for term in phrases) + r")(?!\w)"] if phrases else []
    if measurements:
        expressions.extend([CODE.pattern, MEASURE.pattern])
    if not expressions:
        return text, replacements

    def replace(match):
        index = len(replacements) + 1
        marker = f"⟦LINGUA{index:03d}⟧"
        while marker in text or marker in replacements:
            index += 1
            marker = f"⟦LINGUA{index:03d}⟧"
        notation = match[0].strip()
        replacements[marker] = preferred.get(" ".join(notation.casefold().split()), notation)
        leading = len(match[0]) - len(match[0].lstrip())
        return match[0][:leading] + marker

    return re.sub("|".join(expressions), replace, text, flags=re.IGNORECASE), replacements


def restore_terms(text, replacements):
    if any(text.count(marker) != 1 for marker in replacements):
        return None
    for marker, target in replacements.items():
        text = text.replace(marker, target, 1)
    return text


def normalized_value(value):
    # A space between digits separates the whole number from a mixed fraction.
    value = re.sub(r"(?<=\d)[ \t]+(?=\d)", "\x1f", value)
    return re.sub(r"[^\S\x1f]+", "", value).replace(",", ".").replace("−", "-")


def canonical_measure(match):
    unit = UNITS.fullmatch(match["unit"])
    kind = list(UNIT_FORMS)[int(unit.lastgroup[1:])] if unit else match["unit"].casefold()
    if kind == "unit":
        kind = match["unit"].casefold()
    return normalized_value((match["symbol"] or "") + match["number"]), kind


def values_in(text):
    return [match[0].strip() for match in VALUES.finditer(text)]


def repair_mils(source, translated):
    """Keep the original mil notation when a matching number was mislabeled as inches."""
    original = {}
    for value in MEASURE.finditer(source):
        number, unit = canonical_measure(value)
        original.setdefault(number, {}).setdefault(unit, value[0].strip())

    def preserve(match):
        number, unit = canonical_measure(match)
        candidates = original.get(number, {})
        if unit in ("in", "mil") and set(candidates) == {"mil"}:
            leading = len(match[0]) - len(match[0].lstrip())
            return match[0][:leading] + candidates["mil"]
        return match[0]

    return MEASURE.sub(preserve, translated)


def mpi_finish_rows(text, labels):
    """Match finish labels only in the same or immediately following MPI row line."""
    groups = {}
    anchor, anchor_line = None, -2
    offset = 0
    for line_number, line in enumerate(text.splitlines(keepends=True)):
        codes = sorted(set(" ".join(m[0].upper().split()) for m in MPI_ROW.finditer(line)))
        if codes:
            anchor, anchor_line = tuple(codes), line_number
        elif not labels.search(line):
            anchor = None
        if anchor and line_number <= anchor_line + 1:
            for label in labels.finditer(line):
                groups.setdefault(anchor, []).append((offset + label.start(), offset + label.end(), label[0]))
        offset += len(line)
    return groups


def repair_mpi_finishes(source, translated):
    source_rows = mpi_finish_rows(source, FINISHES)
    target_rows = mpi_finish_rows(translated, POLISH_FINISHES)
    substitutions = []
    for key, candidate in target_rows.items():
        row = source_rows.get(key, [])
        expected = {value.casefold() for _, _, value in row}
        if len(row) == len(candidate) and len(expected) == 1:
            replacement = FINISH_TRANSLATIONS.get(next(iter(expected)))
            if replacement:
                substitutions.extend((start, end, replacement) for start, end, _ in candidate)
    for start, end, replacement in sorted(substitutions, reverse=True):
        translated = translated[:start] + replacement + translated[end:]
    return translated


def repair_coating_terms(source, translated, src, dst):
    """Repair known false friends only when the source has an unambiguous counterpart."""
    if (src, dst) != ("en", "pl"):
        return translated
    gloss = [m[0].casefold() for m in FINISHES.finditer(source)]
    candidates = POLISH_FINISHES.findall(translated)
    if gloss and set(gloss) == {"(gloss)"} and len(gloss) == len(candidates):
        translated = POLISH_FINISHES.sub("(połysk)", translated)
    elif gloss:
        translated = repair_mpi_finishes(source, translated)

    film_terms = list(re.finditer(r"\b(?:dry[ \t]+|wet[ \t]+)?film[ \t]+thickness\b", source, re.I))
    wrong_film = re.compile(r"\bgrubość filmu\b", re.I)
    if (film_terms and all(term[0].lower().startswith("dry") for term in film_terms)
            and len(wrong_film.findall(translated)) == len(film_terms)):
        translated = wrong_film.sub("grubość suchej powłoki", translated)

    zinc = re.findall(r"\bzinc-rich\s+primers?\b", source, re.I)
    if zinc and not re.search(r"\bcopper\b", source, re.I) and len(COPPER_PRIMER.findall(translated)) == len(zinc):
        translated = COPPER_PRIMER.sub(lambda term: ZINC_FORMS[term["noun"].casefold()], translated)

    torque = re.findall(r"\bdo not overtighten\b", source, re.I)
    wrong_torque = re.compile(r"\bnie przekręcaj\b", re.I)
    if torque and not re.search(r"\b(?:turn|twist|rotate)\b", source, re.I) and len(wrong_torque.findall(translated)) == len(torque):
        translated = wrong_torque.sub("nie dokręcać nadmiernie", translated)
    return translated


def restore_numeric_notation(source, translated):
    originals = values_in(source)
    matches = list(VALUES.finditer(translated))
    if list(map(normalized_value, originals)) != [normalized_value(match[0]) for match in matches]:
        return translated
    for original, match in reversed(list(zip(originals, matches, strict=True))):
        leading = len(match[0]) - len(match[0].lstrip())
        translated = translated[:match.start() + leading] + original + translated[match.end():]
    return translated


def checks(source, target):
    expected = values_in(source)
    actual = values_in(target)

    def equivalent(value):
        measure = MEASURE.fullmatch(value)
        return canonical_measure(measure) if measure else normalized_value(value).casefold()

    return (expected, actual) if list(map(equivalent, expected)) != list(map(equivalent, actual)) else None


def coating_terms(source, target, glossary):
    return tuple({**dict(COATING_TERMS if (source, target) == ("en", "pl") else ()), **dict(glossary)}.items())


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
        approved_zinc_form = (
            original in ("zinc-rich primer", "zinc-rich primers")
            and preferred in ("grunt wysokocynkowy", "grunty wysokocynkowe")
            and re.search(r"\bgrunt\w*[ \t]+wysokocynkow\w*\b", translated, re.IGNORECASE)
        )
        if not approved_zinc_form and not contains(translated, preferred):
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
