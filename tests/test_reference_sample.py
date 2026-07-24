from __future__ import annotations

from pathlib import Path

from hy3_subtitle.srt.parser import read_srt


def test_demo_source_and_translation_metadata_match() -> None:
    root = Path(__file__).resolve().parents[1]
    source = root / "examples" / "demo_en.srt"
    translated = root / "examples" / "demo_zh.srt"
    source_doc = read_srt(source)
    translated_doc = read_srt(translated)
    assert len(source_doc.cues) == 3
    assert len(translated_doc.cues) == 3
    assert [cue.original_index for cue in source_doc.cues] == [
        cue.original_index for cue in translated_doc.cues
    ]
    assert [cue.time for cue in source_doc.cues] == [cue.time for cue in translated_doc.cues]
    assert [cue.source_text for cue in source_doc.cues] != [
        cue.source_text for cue in translated_doc.cues
    ]
