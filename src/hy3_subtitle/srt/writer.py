from __future__ import annotations

import os
from pathlib import Path

from ..errors import OutputFileError, ResponseValidationError
from ..models import SubtitleDocument
from .parser import parse_srt


def format_timestamp(value_ms: int) -> str:
    hours, remainder = divmod(value_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    seconds, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def render_srt(
    document: SubtitleDocument,
    *,
    bilingual: bool = False,
    newline: str | None = None,
) -> str:
    separator = newline or document.newline
    blocks: list[str] = []
    for cue in document.cues:
        if cue.translated_lines is None:
            raise ResponseValidationError(f"字幕 {cue.original_index} 缺少译文")
        text_lines = (
            cue.source_lines + cue.translated_lines if bilingual else cue.translated_lines
        )
        if not text_lines or any(not line.strip() for line in text_lines):
            raise ResponseValidationError(f"字幕 {cue.original_index} 包含空文本行")
        timestamp = (
            f"{format_timestamp(cue.time.start_ms)} --> {format_timestamp(cue.time.end_ms)}"
            f"{cue.time.suffix}"
        )
        blocks.append(separator.join([cue.original_index, timestamp, *text_lines]))
    return (separator * 2).join(blocks) + separator


def write_srt_atomic(
    document: SubtitleDocument,
    output_path: Path,
    *,
    encoding: str = "utf-8-sig",
    newline: str | None = None,
    bilingual: bool = False,
    overwrite: bool = False,
) -> None:
    if output_path.exists() and not overwrite:
        raise OutputFileError(f"输出文件已存在：{output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    actual_newline = newline or document.newline
    rendered = render_srt(document, bilingual=bilingual, newline=actual_newline)
    temp_path = output_path.with_name(f"{output_path.name}.tmp-{os.getpid()}")
    try:
        temp_path.write_text(rendered, encoding=encoding, newline="")
        check = temp_path.read_text(encoding=encoding)
        reparsed = parse_srt(check, source_path=temp_path, encoding=encoding, newline=actual_newline)
        if len(reparsed.cues) != len(document.cues):
            raise OutputFileError("输出文件重新解析后的字幕条数不一致")
        for original, result in zip(document.cues, reparsed.cues):
            if original.original_index != result.original_index or original.time != result.time:
                raise OutputFileError("输出文件重新解析后的结构发生变化")
        os.replace(temp_path, output_path)
    except (OSError, UnicodeError, ResponseValidationError, OutputFileError) as exc:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass
        if isinstance(exc, OutputFileError):
            raise
        raise OutputFileError(f"写入输出文件失败：{exc}") from exc
