"""Build sma4.apworld from this folder.

An ``.apworld`` is a zip containing the world package folder (entries like
``sma4/__init__.py`` - verified against zipimporter, which the loader uses to
import the package as ``worlds.sma4``) plus the ``archipelago.json`` manifest
that lives beside this script. Run this file to write ``sma4.apworld`` into
the repository root, ready to drop into an Archipelago install's ``worlds``
folder or attach to a GitHub release.
"""
import zipfile
from pathlib import Path

WORLD_DIR = Path(__file__).resolve().parent
OUTPUT_PATH = WORLD_DIR.parent / "sma4.apworld"
EXCLUDED_FILES = {Path(__file__).name}
EXCLUDED_DIRS = {"__pycache__"}
EXCLUDED_SUFFIXES = {".pyc"}


def build() -> Path:
    with zipfile.ZipFile(OUTPUT_PATH, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(WORLD_DIR.rglob("*")):
            if (path.is_dir()
                    or path.name in EXCLUDED_FILES
                    or path.suffix in EXCLUDED_SUFFIXES
                    or EXCLUDED_DIRS.intersection(path.parts)):
                continue
            zf.write(path, path.relative_to(WORLD_DIR.parent).as_posix())
    return OUTPUT_PATH


if __name__ == "__main__":
    print(f"Wrote {build()}")
