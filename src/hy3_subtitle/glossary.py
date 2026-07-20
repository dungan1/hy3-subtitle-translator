from __future__ import annotations

import csv
import json
from pathlib import Path

from .errors import ConfigurationError


def load_glossary(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    if not path.exists():
        raise ConfigurationError(f"术语表不存在：{path}")
    try:
        if path.suffix.lower() == ".json":
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(payload, dict):
                raise ConfigurationError("JSON 术语表必须是 source -> target 对象")
            pairs = payload.items()
        elif path.suffix.lower() == ".csv":
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
            if not rows or not {"source", "target"}.issubset(rows[0]):
                raise ConfigurationError("CSV 术语表必须包含 source,target 表头")
            pairs = ((row["source"], row["target"]) for row in rows)
        else:
            raise ConfigurationError("术语表仅支持 .json 或 .csv")
        result: dict[str, str] = {}
        for source, target in pairs:
            key, value = str(source).strip(), str(target).strip()
            if not key or not value:
                raise ConfigurationError("术语表不能包含空 source 或 target")
            result[key] = value
        if len(result) > 5000:
            raise ConfigurationError("术语表条目过多，最多支持 5000 条")
        return result
    except (OSError, UnicodeError, json.JSONDecodeError, csv.Error) as exc:
        raise ConfigurationError(f"无法读取术语表：{exc}") from exc

