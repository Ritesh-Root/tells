import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR_NAME = "stl-hackathon-2026-grid-starter"
REQUIRED_FILES = ("val/series.csv", "meta/games.csv")


class DataDirError(Exception):
    pass


class CacheDbError(ValueError):
    pass


def data_dir() -> Path:
    root = Path(os.environ.get("STL_DATA_DIR") or REPO_ROOT.parent / DATA_DIR_NAME)
    for rel in REQUIRED_FILES:
        if not (root / rel).is_file():
            raise DataDirError(
                f"Set STL_DATA_DIR to your copy of the data repo: "
                f"{root} is missing {rel}."
            )
    return root


def cache_db() -> Path:
    path = Path(os.environ.get("TELLS_DB") or REPO_ROOT / ".cache" / "tells.duckdb")
    # every file we create next to it (.lock, .building, .wal) is then covered by .gitignore and the data guard
    if not path.name.lower().endswith(".duckdb"):
        raise CacheDbError(f"TELLS_DB {path} must end in .duckdb.")
    resolved = path.resolve()
    # inside the repo only .cache/ is git-ignored; anywhere else the DB and its sidecars could be committed
    if resolved.is_relative_to(REPO_ROOT.resolve()) and not resolved.is_relative_to((REPO_ROOT / ".cache").resolve()):
        raise CacheDbError(f"TELLS_DB {path} is inside the repo but not under {REPO_ROOT / '.cache'}; use a path in .cache/ or outside the repo.")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
