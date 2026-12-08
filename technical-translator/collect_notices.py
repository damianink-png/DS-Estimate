"""Copy license notices from the exact Python wheels used to freeze the app."""

import shutil
import sys
from importlib.metadata import distribution
from pathlib import Path

root = Path(sys.argv[1]) / "python-notices"
for name in ("pypdf", "pypdfium2", "Pillow", "reportlab", "lxml", "tkinterdnd2", "PyInstaller"):
    package = distribution(name)
    destination = root / name
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "version.txt").write_text(package.version + "\n", encoding="utf-8")
    for entry in package.files or ():
        if entry.name.lower().startswith(("license", "copying", "notice", "copyright")):
            source = package.locate_file(entry)
            if source.is_file():
                relative = Path(*entry.parts)
                if relative.is_absolute() or ".." in relative.parts:
                    continue
                target = destination / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
