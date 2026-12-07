"""Apply the portable build's changes to the exact upstream source release."""

import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("upstream", type=Path)
    args = parser.parse_args()
    pdf = args.upstream / "src" / "forma" / "documents" / "pdf.py"
    source = pdf.read_text(encoding="utf-8")
    marker = '            "translate-table-text": True,\n'
    if source.count(marker) != 1:
        raise RuntimeError("The PDF configuration in upstream v0.17.0 has changed")
    pdf.write_text(
        source.replace(
            marker,
            marker
            + "            # Forma already validated the text layer and routes scans to OCR.\n"
            + '            "skip-scanned-detection": True,\n',
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
