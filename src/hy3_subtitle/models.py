from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal


@dataclass(frozen=True)
class TimeRange:
    start_ms: int
    end_ms: int
    suffix: str = ""


@dataclass
class SubtitleCue:
    uid: str
    original_index: str
    order: int
    time: TimeRange
    source_lines: list[str]
    translated_lines: list[str] | None = None

    @property
    def source_text(self) -> str:
        return "\n".join(self.source_lines)

    @property
    def translated_text(self) -> str | None:
        if self.translated_lines is None:
            return None
        return "\n".join(self.translated_lines)


@dataclass
class SubtitleDocument:
    source_path: Path
    encoding: str
    newline: Literal["\n", "\r\n"]
    cues: list[SubtitleCue]
    source_sha256: str
    warnings: list[str] = field(default_factory=list)


@dataclass
class TranslationBrief:
    source_language: str
    target_language: str
    domain: str | None = None
    tone: str = "neutral"
    audience: str | None = None
    glossary: dict[str, str] = field(default_factory=dict)
    constraints: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "TranslationBrief":
        return cls(
            source_language=str(value["source_language"]),
            target_language=str(value["target_language"]),
            domain=value.get("domain"),
            tone=str(value.get("tone", "neutral")),
            audience=value.get("audience"),
            glossary={str(k): str(v) for k, v in value.get("glossary", {}).items()},
            constraints=[str(item) for item in value.get("constraints", [])],
        )


@dataclass(frozen=True)
class TranslationItem:
    id: str
    text: str


@dataclass(frozen=True)
class TranslationBatch:
    batch_id: str
    context_before: list[TranslationItem]
    targets: list[TranslationItem]
    context_after: list[TranslationItem]
    estimated_chars: int


@dataclass(frozen=True)
class TranslationResult:
    id: str
    text: str


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass
class ProviderResponse:
    content: str
    usage: TokenUsage | None = None
    request_id: str | None = None


@dataclass
class TranslationReport:
    output_path: Path
    cue_count: int
    batch_count: int
    api_batches: int
    cache_hits: int
    retries: int
    warnings: list[str]
    usage: TokenUsage = field(default_factory=TokenUsage)

