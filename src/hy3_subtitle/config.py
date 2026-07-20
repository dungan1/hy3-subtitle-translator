from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from .errors import ConfigurationError, ProviderConfigurationError
from .languages import normalize_language
from .util.hashing import sha256_text


@dataclass
class AppConfig:
    input_path: Path
    target_language: str
    output_path: Path | None = None
    source_language: str | None = None
    context: str = ""
    style: str = "neutral"
    instruction: str = ""
    glossary_path: Path | None = None
    bilingual: bool = False
    output_encoding: str = "utf-8-sig"
    newline: str = "auto"
    overwrite: bool = False
    concurrency: int = 4
    batch_chars: int = 6000
    batch_items: int = 40
    context_before: int = 4
    context_after: int = 2
    retries: int = 4
    timeout: float = 120.0
    resume: bool = True
    strict: bool = True
    dry_run: bool = False
    use_cache: bool = True
    cache_path: Path | None = None
    base_url: str | None = None
    api_key: str | None = None
    model: str | None = None
    enable_reasoning_parameter: bool = False

    def normalized(self) -> "AppConfig":
        self.input_path = self.input_path.expanduser().resolve()
        if self.output_path is None:
            lang = normalize_language(self.target_language)
            self.output_path = self.input_path.with_name(
                f"{self.input_path.stem}.{lang.filename}.srt"
            )
        else:
            self.output_path = self.output_path.expanduser().resolve()
        if self.glossary_path is not None:
            self.glossary_path = self.glossary_path.expanduser().resolve()
        self.source_language = (
            normalize_language(self.source_language).display if self.source_language else None
        )
        self.target_language = normalize_language(self.target_language).display
        self.base_url = self.base_url or os.getenv(
            "HY3_BASE_URL", "https://tokenhub.tencentmaas.com/v1"
        )
        self.api_key = self.api_key or os.getenv("HY3_API_KEY")
        self.model = self.model or os.getenv("HY3_MODEL", "hy3")
        return self

    def validate(self, *, require_provider: bool = True) -> None:
        if not self.input_path.exists() or not self.input_path.is_file():
            raise ConfigurationError(f"输入文件不存在：{self.input_path}")
        if self.input_path.suffix.lower() != ".srt":
            raise ConfigurationError("输入文件必须是 .srt 文件")
        if self.output_path is None:
            raise ConfigurationError("未生成输出路径")
        if self.input_path == self.output_path:
            raise ConfigurationError("输入路径和输出路径不能相同")
        if self.output_path.exists() and not self.overwrite:
            raise ConfigurationError(f"输出文件已存在：{self.output_path}；使用 --overwrite 覆盖")
        if not 1 <= self.concurrency <= 32:
            raise ConfigurationError("并发数必须在 1 到 32 之间")
        if self.batch_chars < 500 or self.batch_items < 1:
            raise ConfigurationError("batch-chars 至少为 500，batch-items 至少为 1")
        if self.context_before < 0 or self.context_after < 0:
            raise ConfigurationError("上下文条数不能为负数")
        if self.retries < 0 or self.timeout <= 0:
            raise ConfigurationError("重试次数不能为负数，超时必须大于 0")
        if self.newline not in {"auto", "lf", "crlf"}:
            raise ConfigurationError("newline 必须是 auto、lf 或 crlf")
        if require_provider and not self.dry_run:
            if not self.base_url:
                raise ProviderConfigurationError("缺少 HY3_BASE_URL 或 --base-url")
            if not self.api_key:
                raise ProviderConfigurationError("缺少 HY3_API_KEY 或 --api-key")

    def translation_hash(self, glossary: dict[str, str], prompt_version: str) -> str:
        data = {
            "source_language": self.source_language,
            "target_language": self.target_language,
            "context": self.context.strip(),
            "style": self.style,
            "instruction": self.instruction.strip(),
            "glossary": dict(sorted(glossary.items())),
            "bilingual": self.bilingual,
            "model": self.model,
            "prompt_version": prompt_version,
        }
        return sha256_text(json.dumps(data, ensure_ascii=False, sort_keys=True))
