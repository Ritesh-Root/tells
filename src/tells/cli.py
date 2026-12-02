import argparse
import os
import sys
import threading
import time
import unicodedata
import webbrowser

from tells.config import REPO_ROOT, CacheDbError, DataDirError, cache_db, data_dir


def _safe(msg: object) -> str:
    """Drop control, format and line/paragraph-separator characters from text that may come from the data clone; keep newlines."""
    return "".join(c for c in str(msg) if c == "\n" or unicodedata.category(c) not in {"Cc", "Cf", "Zl", "Zp"})


def _positive_int(value: str) -> int:
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return n


def _ingest(args: argparse.Namespace) -> int:
    from tells.ingest.store import (  # deferred: keeps `serve` light
        DbInUseError,
        IngestError,
        SelectionError,
        ingest,
    )

    started = time.perf_counter()
    try:
        counts = ingest(data_dir(), cache_db(), series_ids=args.series, team=args.team, workers=args.workers)
    except (DataDirError, CacheDbError, SelectionError, DbInUseError) as e:
        print(_safe(e), file=sys.stderr)
        return 2
    except IngestError as e:
        print(_safe(e), file=sys.stderr)
        return 1
    for table, n in counts.items():
        print(f"{table}: {n}")
    print(f"{time.perf_counter() - started:.1f} seconds")
    return 0


def _port(value: str) -> int:
    n = int(value)
    if not 1 <= n <= 65535:
        raise argparse.ArgumentTypeError("must be 1-65535")
    return n


def _serve(args: argparse.Namespace) -> int:
    try:
        db = cache_db()
    except CacheDbError as e:
        print(_safe(e), file=sys.stderr)
        return 2
    if not db.is_file():
        print(_safe(f"No cache at {db}. Run `tells ingest` first."), file=sys.stderr)
        return 2
    import duckdb
    import uvicorn  # deferred: `tells ingest` should not pay for the web stack

    from tells.api.app import create_app

    web = REPO_ROOT / "web" / "dist"
    try:
        app = create_app(db, web if web.is_dir() else None)
    except duckdb.Error:
        print(_safe(f"Could not open {db}: close other programs using it"), file=sys.stderr)
        return 2
    url = f"http://127.0.0.1:{args.port}/"

    class Server(uvicorn.Server):
        async def startup(self, sockets=None) -> None:
            await super().startup(sockets)  # exits on a bind failure, before the tab could open
            if self.started and not args.no_browser:
                threading.Thread(target=webbrowser.open, args=[url], daemon=True).start()

    try:
        Server(uvicorn.Config(app, host="127.0.0.1", port=args.port)).run()
    except KeyboardInterrupt:  # Ctrl-C: uvicorn shut down gracefully, then re-raised SIGINT
        return 0
    except SystemExit as e:
        if e.code in (0, None):
            raise
        print(f"Could not start the server on 127.0.0.1:{args.port}. Is another program using the port? Try --port.", file=sys.stderr)
        return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tells")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("ingest", help="rebuild the DuckDB cache from the data repo")
    p.add_argument("--series", action="extend", nargs="+", metavar="ID", help="ingest only these series")
    p.add_argument("--team", metavar="NAME", help="ingest only the series this team played")
    p.add_argument("--workers", type=_positive_int, default=os.cpu_count() or 1, metavar="N", help="worker processes (default: all cores)")
    p.set_defaults(run=_ingest)
    p = sub.add_parser("serve", help="serve the local API (and the built front end) on 127.0.0.1")
    p.add_argument("--port", type=_port, default=8765, help="port (default: 8765)")
    p.add_argument("--no-browser", action="store_true", help="do not open a browser tab")
    p.set_defaults(run=_serve)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
