from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    code: str | None
    display: str
    filename: str


_LANGUAGES: dict[str, Language] = {}


def _register(language: Language, *aliases: str) -> None:
    for alias in aliases:
        _LANGUAGES[alias.casefold()] = language


_register(Language("zh-CN", "简体中文", "zh-CN"), "zh", "zh-cn", "中文", "简体中文", "chinese")
_register(Language("zh-TW", "繁体中文", "zh-TW"), "zh-tw", "繁体中文", "traditional chinese")
_register(Language("en", "英语", "en"), "en", "english", "英语", "英文")
_register(Language("ja", "日语", "ja"), "ja", "jp", "japanese", "日语", "日文")
_register(Language("ko", "韩语", "ko"), "ko", "korean", "韩语", "韩文")
_register(Language("fr", "法语", "fr"), "fr", "french", "法语")
_register(Language("de", "德语", "de"), "de", "german", "德语")
_register(Language("es", "西班牙语", "es"), "es", "spanish", "西班牙语")
_register(Language("ru", "俄语", "ru"), "ru", "russian", "俄语")


def normalize_language(value: str) -> Language:
    cleaned = value.strip()
    known = _LANGUAGES.get(cleaned.casefold())
    if known:
        return known
    slug = re.sub(r"[^\w.-]+", "-", cleaned, flags=re.UNICODE).strip("-_.").lower()
    return Language(None, cleaned, slug or "translated")

