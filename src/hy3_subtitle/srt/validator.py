from __future__ import annotations

import re

from ..errors import ResponseValidationError
from ..models import SubtitleDocument

_TAG_RE = re.compile(r"</?(?:i|b|u|font)(?:\s+[^>]*)?>|\{\\[^}]+\}", re.IGNORECASE)


def extract_tags(text: str) -> list[str]:
    return sorted(_TAG_RE.findall(text))


def validate_tag_preservation(source: str, translated: str) -> None:
    if extract_tags(source) != extract_tags(translated):
        raise ResponseValidationError("字幕格式标签在翻译后发生变化")


def validate_translated_document(
    source: SubtitleDocument, translated: SubtitleDocument
) -> list[str]:
    if len(source.cues) != len(translated.cues):
        raise ResponseValidationError("输出字幕条数与输入不一致")
    warnings: list[str] = []
    for original, result in zip(source.cues, translated.cues):
        if original.original_index != result.original_index:
            raise ResponseValidationError("输出字幕编号发生变化")
        if original.time != result.time:
            raise ResponseValidationError("输出字幕时间轴发生变化")
        translated_text = result.translated_text
        if not translated_text or not translated_text.strip():
            raise ResponseValidationError(f"字幕 {original.original_index} 的译文为空")
        validate_tag_preservation(original.source_text, translated_text)
        if translated_text.strip() == original.source_text.strip():
            warnings.append(f"字幕 {original.original_index} 的译文与原文相同")
    return warnings

