from __future__ import annotations

from pathlib import Path

from hy3_subtitle.srt.parser import read_srt


def test_reference_source_and_translation_metadata_match() -> None:
    root = Path(__file__).resolve().parents[1]
    sample_dir = root / "参考样例"
    source = next(path for path in sample_dir.glob("*.srt") if ".translated" not in path.name)
    translated = next(sample_dir.glob("*.translated.srt"))
    source_doc = read_srt(source)
    translated_doc = read_srt(translated)
    assert len(source_doc.cues) == 406
    assert len(translated_doc.cues) == 406
    assert [cue.original_index for cue in source_doc.cues] == [
        cue.original_index for cue in translated_doc.cues
    ]
    assert [cue.time for cue in source_doc.cues] == [cue.time for cue in translated_doc.cues]

