from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path


class Checkpoint:
    SCHEMA_VERSION = 1

    def __init__(
        self,
        path: Path,
        *,
        source_sha256: str,
        config_hash: str,
        enabled: bool = True,
    ) -> None:
        self.path = path
        self.source_sha256 = source_sha256
        self.config_hash = config_hash
        self.enabled = enabled

    def load(self) -> dict[str, str]:
        if not self.enabled or not self.path.exists():
            return {}
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            corrupt = self.path.with_suffix(self.path.suffix + ".corrupt")
            try:
                os.replace(self.path, corrupt)
            except OSError:
                pass
            return {}
        if (
            payload.get("schema_version") != self.SCHEMA_VERSION
            or payload.get("source_sha256") != self.source_sha256
            or payload.get("config_hash") != self.config_hash
        ):
            return {}
        completed = payload.get("completed", {})
        if not isinstance(completed, dict):
            return {}
        return {str(key): str(value) for key, value in completed.items()}

    def save(self, completed: dict[str, str]) -> None:
        if not self.enabled:
            return
        payload = {
            "schema_version": self.SCHEMA_VERSION,
            "source_sha256": self.source_sha256,
            "config_hash": self.config_hash,
            "completed": dict(sorted(completed.items())),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_name(f"{self.path.name}.tmp-{os.getpid()}")
        temp.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        os.replace(temp, self.path)

    def complete(self) -> None:
        if self.enabled:
            self.path.unlink(missing_ok=True)

