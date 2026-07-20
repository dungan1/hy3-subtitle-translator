from __future__ import annotations

from pathlib import Path

from hy3_subtitle.models import TranslationBrief
from hy3_subtitle.storage.cache import TranslationCache
from hy3_subtitle.storage.checkpoint import Checkpoint


def test_cache_translation_and_brief(tmp_path: Path) -> None:
    path = tmp_path / "cache.db"
    brief = TranslationBrief(source_language="英语", target_language="中文")
    with TranslationCache(path) as cache:
        assert cache.get_translation("key") is None
        cache.put_translation("key", "hello", "你好")
        assert cache.get_translation("key") == "你好"
        cache.put_brief("brief", brief)
        assert cache.get_brief("brief") == brief
        assert cache.stats() == {"translations": 1, "analysis_briefs": 1}


def test_checkpoint_requires_matching_hashes(tmp_path: Path) -> None:
    path = tmp_path / "job.json"
    checkpoint = Checkpoint(path, source_sha256="source", config_hash="config")
    checkpoint.save({"cue-000001": "你好"})
    assert checkpoint.load() == {"cue-000001": "你好"}
    wrong = Checkpoint(path, source_sha256="changed", config_hash="config")
    assert wrong.load() == {}
    checkpoint.complete()
    assert not path.exists()


def test_corrupt_checkpoint_is_quarantined(tmp_path: Path) -> None:
    path = tmp_path / "job.json"
    path.write_text("{broken", encoding="utf-8")
    checkpoint = Checkpoint(path, source_sha256="source", config_hash="config")
    assert checkpoint.load() == {}
    assert not path.exists()
    assert Path(str(path) + ".corrupt").exists()

