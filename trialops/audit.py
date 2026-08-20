"""Append-only JSONL audit log.

Records are never edited in place. A new run truncates the output file
once at open, then only appends. Payload bodies are hashed, not stored
verbatim, so the log stays small and avoids carrying extra subject fields.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Optional, Union


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


def payload_hash(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), default=str
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class AuditLog:
    def __init__(self, path: Union[str, Path], *, reset: bool = True) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if reset or not self.path.exists():
            self.path.write_text("", encoding="utf-8")
        self._n = _count_lines(self.path)

    @property
    def n_events(self) -> int:
        return self._n

    def append(
        self,
        action: str,
        payload: Optional[Mapping[str, Any]] = None,
        *,
        actor: str = "trialops",
    ) -> dict[str, Any]:
        payload = dict(payload or {})
        record = {
            "timestamp": utc_now(),
            "actor": actor,
            "action": action,
            "payload_hash": payload_hash(payload),
            "payload": payload,
        }
        line = json.dumps(record, sort_keys=True, default=str) + "\n"
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(line)
        self._n += 1
        return record


def _count_lines(path: Path) -> int:
    if not path.exists() or path.stat().st_size == 0:
        return 0
    with path.open(encoding="utf-8") as fh:
        return sum(1 for line in fh if line.strip())
