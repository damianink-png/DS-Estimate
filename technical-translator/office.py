"""Translate plain Office text without rewriting unrelated package members."""

import hashlib
import re
import tempfile
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

from lxml import etree

WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
SHEET = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
SPACE = "{http://www.w3.org/XML/1998/namespace}space"
WORD_PART = re.compile(r"word/(document|header\d+|footer\d+|footnotes|endnotes)\.xml")
SHEET_PART = re.compile(r"xl/worksheets/sheet\d+\.xml")
TYPES = (".docx", ".xlsx")


def trees(archive, pattern):
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    return {
        name: etree.fromstring(archive.read(name), parser)
        for name in sorted(archive.namelist())
        if pattern.fullmatch(name)
    }


def word_text(parts):
    for name, root in parts.items():
        for paragraph in root.iter(WORD + "p"):
            runs = [node for node in paragraph if node.tag != WORD + "pPr"]
            if not runs or any(run.tag != WORD + "r" for run in runs):
                continue
            if any(node.tag not in (WORD + "rPr", WORD + "t") for run in runs for node in run):
                continue
            properties = (run.find(WORD + "rPr") for run in runs)
            styles = {etree.tostring(style, with_tail=False) if style is not None else b""
                      for style in properties}
            if len(styles) > 1:
                continue
            nodes = tuple(node for run in runs for node in run.findall(WORD + "t"))
            if nodes and "".join(node.text or "" for node in nodes).strip():
                yield name, nodes


def sheet_text(archive, parts):
    shared_indexes = set()
    for name, root in parts.items():
        for cell in root.iter(SHEET + "c"):
            if cell.find(SHEET + "f") is not None:
                continue
            kind = cell.get("t")
            if kind == "s":
                value = cell.findtext(SHEET + "v", default="")
                if value.isascii() and value.isdigit():
                    shared_indexes.add(int(value))
            elif kind == "inlineStr":
                inline = cell.find(SHEET + "is")
                if inline is not None and len(inline) == 1 and inline[0].tag == SHEET + "t" and (inline[0].text or "").strip():
                    yield name, (inline[0],)
    name = "xl/sharedStrings.xml"
    if shared_indexes and name in archive.namelist():
        parts[name] = etree.fromstring(archive.read(name), etree.XMLParser(resolve_entities=False, no_network=True))
        for index, item in enumerate(parts[name].findall(SHEET + "si")):
            if index in shared_indexes and len(item) == 1 and item[0].tag == SHEET + "t" and (item[0].text or "").strip():
                yield name, (item[0],)


def contents(archive, extension):
    if extension == ".docx":
        parts = trees(archive, WORD_PART)
        return parts, list(word_text(parts))
    parts = trees(archive, SHEET_PART)
    return parts, list(sheet_text(archive, parts))


def read_office(path):
    with ZipFile(path) as archive:
        _, units = contents(archive, path.suffix.lower())
        return ["".join(node.text or "" for node in nodes) for _, nodes in units]


def fingerprint(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def write_office(source, destination, segments, source_digest):
    if fingerprint(source) != source_digest:
        raise ValueError("Dokument zmienił się po odczycie. Przetłumacz go ponownie.")
    if source.resolve() == destination.resolve():
        raise ValueError("Wybierz inną ścieżkę niż plik oryginalny.")
    if source.suffix.lower() != destination.suffix.lower():
        raise ValueError("Eksport Office musi mieć ten sam format co oryginał.")
    translations = defaultdict(list)
    originals = defaultdict(list)
    failed_pages = {segment.page for segment in segments if segment.failed}
    for segment in segments:
        if segment.page in failed_pages:
            continue
        translations[segment.page].append(segment.translation)
        originals[segment.page].append(segment.original)
    with ZipFile(source) as archive:
        parts, units = contents(archive, source.suffix.lower())
        if any(index > len(units) for index in translations):
            raise ValueError("Zmieniono dokument po tłumaczeniu. Przetłumacz go ponownie.")
        changed = set()
        for index, (name, nodes) in enumerate(units, 1):
            if index not in translations:
                continue
            text = "".join(node.text or "" for node in nodes)
            if not all(original in text for original in originals[index]):
                raise ValueError("Zmieniono tekst dokumentu po tłumaczeniu. Przetłumacz go ponownie.")
            value = " ".join(translations[index])
            if source.suffix.lower() == ".xlsx" and len(value.encode("utf-16-le")) // 2 > 32767:
                raise ValueError(f"Tłumaczenie pozycji {index} przekracza limit długości komórki XLSX.")
            leading = text[:len(text) - len(text.lstrip())]
            trailing = text[len(text.rstrip()):]
            nodes[0].text = leading + value + trailing
            if leading or trailing:
                nodes[0].set(SPACE, "preserve")
            for node in nodes[1:]:
                node.text = ""
            changed.add(name)
        with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".tmp", delete=False) as file:
            temporary = Path(file.name)
        try:
            with ZipFile(temporary, "w") as output:
                for info in archive.infolist():
                    data = (etree.tostring(parts[info.filename], encoding="utf-8", xml_declaration=True)
                            if info.filename in changed else archive.read(info.filename))
                    output.writestr(info, data)
            if fingerprint(source) != source_digest:
                raise ValueError("Dokument zmienił się podczas eksportu.")
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
