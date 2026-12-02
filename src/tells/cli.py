import argparse
import os
import sys
import time

from tells.config import DataDirError, cache_db, data_dir
from tells.ingest.store import IngestError, SelectionError, ingest


def _ingest(args: argparse.Namespace) -> int:
    started = time.perf_counter()
    try:
        counts = ingest(data_dir(), cache_db(), series_ids=args.series, team=args.team, workers=args.workers)
    except (DataDirError, SelectionError) as e:
        print(e, file=sys.stderr)
        return 2
    except IngestError as e:
        print(e, file=sys.stderr)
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
    p.add_argument("--workers", type=int, default=os.cpu_count() or 1, metavar="N", help="worker processes (default: all cores)")
    p.set_defaults(run=_ingest)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
