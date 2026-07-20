from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest

from hy3_subtitle.errors import SrtParseError
from hy3_subtitle.srt.parser import parse_srt, read_srt
from hy3_subtitle.srt.writer import render_srt, write_srt_atomic

from conftest import SAMPLE_SRT


def test_parse_multiline_and_metadata() -> None:
    document = parse_srt(SAMPLE_SRT)
    assert len(document.cues) == 3
    assert document.cues[0].uid == "cue-000001"
    assert document.cues[0].time.start_ms == 1000
    assert document.cues[1].source_lines == ["This is line one.", "This is line two."]


def test_parse_non_contiguous_and_duplicate_indices_warns() -> None:
    text = SAMPLE_SRT.replace("\n2\n", "\n1\n")
    document = parse_srt(text)
    assert any("重复" in warning for warning in document.warnings)
    assert any("不连续" in warning for warning in document.warnings)


@pytest.mark.parametrize(
    "bad_text",
    [
        "1\nnot a timestamp\nhello\n",
        "1\n00:00:02,000 --> 00:00:01,000\nhello\n",
        "1\n00:00:01,000 --> 00:00:02,000\n\n",
    ],
)
def test_invalid_srt_fails(bad_text: str) -> None:
    with pytest.raises(SrtParseError):
        parse_srt(bad_text)


def test_render_and_atomic_write_preserve_structure(sample_srt_path: Path, tmp_path: Path) -> None:
    source = read_srt(sample_srt_path)
    translated = deepcopy(source)
    for cue in translated.cues:
        cue.translated_lines = [f"译文 {cue.original_index}"]
    output = tmp_path / "out.srt"
    write_srt_atomic(translated, output, bilingual=False)
    reparsed = read_srt(output)
    assert len(reparsed.cues) == len(source.cues)
    assert [cue.original_index for cue in reparsed.cues] == [cue.original_index for cue in source.cues]
    assert [cue.time for cue in reparsed.cues] == [cue.time for cue in source.cues]
    assert "译文 1" in render_srt(translated)


def test_utf8_bom_input(tmp_path: Path) -> None:
    path = tmp_path / "bom.srt"
    path.write_text(SAMPLE_SRT, encoding="utf-8-sig")
    document = read_srt(path)
    assert document.encoding == "utf-8-sig"
    assert len(document.cues) == 3

