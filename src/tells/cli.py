import argparse
import os
import sys
import time
import unicodedata

from tells.config import CacheDbError, DataDirError, cache_db, data_dir
from tells.ingest.store import IngestError, SelectionError, ingest


def _safe(msg: object) -> str:
    """Drop control, format and line/paragraph-separator characters from text that may come from the data clone; keep newlines."""
    return "".join(c for c in str(msg) if c == "\n" or unicodedata.category(c) not in {"Cc", "Cf", "Zl", "Zp"})


def _positive_int(value: str) -> int:
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return n


def _ingest(args: argparse.Namespace) -> int:
    started = time.perf_counter()
    try:
        counts = ingest(data_dir(), cache_db(), series_ids=args.series, team=args.team, workers=args.workers)
    except (DataDirError, CacheDbError, SelectionError) as e:
        print(_safe(e), file=sys.stderr)
        return 2
    except IngestError as e:
        print(_safe(e), file=sys.stderr)
        return 1
    for table, n in counts.items():
        print(f"{table}: {n}")
    print(f"{time.perf_counter() - started:.1f} seconds")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tells")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("ingest", help="rebuild the DuckDB cache from the data repo")
    p.add_argument("--series", action="extend", nargs="+", metavar="ID", help="ingest only these series")
    p.add_argument("--team", metavar="NAME", help="ingest only the series this team played")
    p.add_argument("--workers", type=_positive_int, default=os.cpu_count() or 1, metavar="N", help="worker processes (default: all cores)")
    p.set_defaults(run=_ingest)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
