from __future__ import annotations

import re
from pathlib import Path

from ..errors import SrtParseError
from ..models import SubtitleCue, SubtitleDocument, TimeRange
from ..util.encoding import read_text_file
from ..util.hashing import sha256_text

_TIMESTAMP_RE = re.compile(
    r"^(?P<sh>\d{1,2}):(?P<sm>[0-5]\d):(?P<ss>[0-5]\d)[,.](?P<sms>\d{3})\s*"
    r"-->\s*"
    r"(?P<eh>\d{1,2}):(?P<em>[0-5]\d):(?P<es>[0-5]\d)[,.](?P<ems>\d{3})"
    r"(?P<suffix>\s+.*)?$"
)


def _to_ms(hours: str, minutes: str, seconds: str, millis: str) -> int:
    return ((int(hours) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int(millis)


def _parse_time(value: str, cue_number: int) -> TimeRange:
    match = _TIMESTAMP_RE.match(value.strip())
    if not match:
        raise SrtParseError(f"第 {cue_number} 个字幕块的时间轴无效：{value!r}")
    start = _to_ms(match["sh"], match["sm"], match["ss"], match["sms"])
    end = _to_ms(match["eh"], match["em"], match["es"], match["ems"])
    if end < start:
        raise SrtParseError(f"第 {cue_number} 个字幕块结束时间早于开始时间")
    return TimeRange(start_ms=start, end_ms=end, suffix=match["suffix"] or "")


def parse_srt(
    text: str,
    *,
    source_path: Path = Path("<memory>.srt"),
    encoding: str = "utf-8",
    newline: str = "\n",
    source_sha256: str | None = None,
) -> SubtitleDocument:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    lines = normalized.split("\n")
    cues: list[SubtitleCue] = []
    warnings: list[str] = []
    position = 0

    while position < len(lines):
        while position < len(lines) and not lines[position].strip():
            position += 1
        if position >= len(lines):
            break

        index = lines[position].strip()
        position += 1
        if position >= len(lines):
            raise SrtParseError(f"字幕编号 {index!r} 后缺少时间轴")
        time_line = lines[position]
        position += 1
        time_range = _parse_time(time_line, len(cues) + 1)

        text_lines: list[str] = []
        while position < len(lines) and lines[position].strip():
            text_lines.append(lines[position].strip())
            position += 1
        if not text_lines:
            raise SrtParseError(f"字幕编号 {index!r} 没有文本")
        cues.append(
            SubtitleCue(
                uid=f"cue-{len(cues) + 1:06d}",
                original_index=index,
                order=len(cues),
                time=time_range,
                source_lines=text_lines,
            )
        )

    if not cues:
        raise SrtParseError("文件中没有合法字幕")

    seen: set[str] = set()
    numeric_indices: list[int] = []
    for cue in cues:
        if cue.original_index in seen:
            warnings.append(f"字幕编号重复：{cue.original_index}")
        seen.add(cue.original_index)
        if cue.original_index.isdigit():
            numeric_indices.append(int(cue.original_index))
    if len(numeric_indices) == len(cues):
        expected = list(range(numeric_indices[0], numeric_indices[0] + len(cues)))
        if numeric_indices != expected:
            warnings.append("字幕编号不连续；输出仍保留原编号")
    for previous, current in zip(cues, cues[1:]):
        if current.time.start_ms < previous.time.end_ms:
            warnings.append(f"时间轴重叠：{previous.original_index} -> {current.original_index}")

    return SubtitleDocument(
        source_path=source_path,
        encoding=encoding,
        newline="\r\n" if newline == "\r\n" else "\n",
        cues=cues,
        source_sha256=source_sha256 or sha256_text(text),
        warnings=warnings,
    )


def read_srt(path: Path) -> SubtitleDocument:
    decoded = read_text_file(path)
    return parse_srt(
        decoded.text,
        source_path=path,
        encoding=decoded.encoding,
        newline=decoded.newline,
        source_sha256=decoded.sha256,
    )

