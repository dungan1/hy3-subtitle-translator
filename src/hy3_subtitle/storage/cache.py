from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from platformdirs import user_cache_dir

from ..models import TranslationBrief


def default_cache_path() -> Path:
    return Path(user_cache_dir("hy3-subtitle")) / "cache.db"


class TranslationCache:
    def __init__(self, path: Path | None = None, *, enabled: bool = True) -> None:
        self.enabled = enabled
        self.path = path or default_cache_path()
        self._lock = Lock()
        self._connection: sqlite3.Connection | None = None
        if enabled:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._connection = sqlite3.connect(self.path)
            self._connection.execute("PRAGMA journal_mode=WAL")
            self._connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS translations (
                    cache_key TEXT PRIMARY KEY,
                    source_text TEXT NOT NULL,
                    translated_text TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_accessed_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS analysis_briefs (
                    cache_key TEXT PRIMARY KEY,
                    brief_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_accessed_at TEXT NOT NULL
                );
                """
            )
            self._connection.commit()

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def get_translation(self, cache_key: str) -> str | None:
        if not self.enabled or self._connection is None:
            return None
        with self._lock:
            row = self._connection.execute(
                "SELECT translated_text FROM translations WHERE cache_key = ?", (cache_key,)
            ).fetchone()
            if row:
                self._connection.execute(
                    "UPDATE translations SET last_accessed_at = ? WHERE cache_key = ?",
                    (self._now(), cache_key),
                )
                self._connection.commit()
                return str(row[0])
        return None

    def put_translation(self, cache_key: str, source_text: str, translated_text: str) -> None:
        if not self.enabled or self._connection is None:
            return
        now = self._now()
        with self._lock:
            self._connection.execute(
                """INSERT INTO translations(cache_key, source_text, translated_text, created_at, last_accessed_at)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(cache_key) DO UPDATE SET
                     translated_text=excluded.translated_text,
                     last_accessed_at=excluded.last_accessed_at""",
                (cache_key, source_text, translated_text, now, now),
            )
            self._connection.commit()

    def get_brief(self, cache_key: str) -> TranslationBrief | None:
        if not self.enabled or self._connection is None:
            return None
        with self._lock:
            row = self._connection.execute(
                "SELECT brief_json FROM analysis_briefs WHERE cache_key = ?", (cache_key,)
            ).fetchone()
            if not row:
                return None
            self._connection.execute(
                "UPDATE analysis_briefs SET last_accessed_at = ? WHERE cache_key = ?",
                (self._now(), cache_key),
            )
            self._connection.commit()
        return TranslationBrief.from_dict(json.loads(str(row[0])))

    def put_brief(self, cache_key: str, brief: TranslationBrief) -> None:
        if not self.enabled or self._connection is None:
            return
        now = self._now()
        value = json.dumps(brief.to_dict(), ensure_ascii=False, sort_keys=True)
        with self._lock:
            self._connection.execute(
                """INSERT INTO analysis_briefs(cache_key, brief_json, created_at, last_accessed_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(cache_key) DO UPDATE SET
                     brief_json=excluded.brief_json,
                     last_accessed_at=excluded.last_accessed_at""",
                (cache_key, value, now, now),
            )
            self._connection.commit()

    def stats(self) -> dict[str, int]:
        if not self.enabled or self._connection is None:
            return {"translations": 0, "analysis_briefs": 0}
        with self._lock:
            translations = self._connection.execute("SELECT COUNT(*) FROM translations").fetchone()[0]
            briefs = self._connection.execute("SELECT COUNT(*) FROM analysis_briefs").fetchone()[0]
        return {"translations": int(translations), "analysis_briefs": int(briefs)}

    def clear(self) -> None:
        if not self.enabled or self._connection is None:
            return
        with self._lock:
            self._connection.execute("DELETE FROM translations")
            self._connection.execute("DELETE FROM analysis_briefs")
            self._connection.commit()

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def __enter__(self) -> "TranslationCache":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

