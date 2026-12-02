import json
from collections.abc import Iterator
from compression import zstd
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class FeedEvent:
    ts: float  # envelope occurredAt, epoch seconds
    seq: int  # envelope sequenceNumber (shared by every event in the envelope)
    event: dict


def iter_events(path: Path) -> Iterator[FeedEvent]:
    """Yield every event of a GRID feed in file order, one envelope at a time."""
    with zstd.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            env = json.loads(line)
            ts = datetime.fromisoformat(env["occurredAt"]).timestamp()
            for event in env["events"]:
                yield FeedEvent(ts, env["sequenceNumber"], event)
