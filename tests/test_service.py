from __future__ import annotations

from pathlib import Path

import pytest

from conftest import FakeProvider
from hy3_subtitle.config import AppConfig
from hy3_subtitle.srt.parser import read_srt
from hy3_subtitle.storage.cache import TranslationCache
from hy3_subtitle.translation.service import TranslationService, build_dry_run_plan


def make_config(input_path: Path, output_path: Path) -> AppConfig:
    return AppConfig(
        input_path=input_path,
        output_path=output_path,
        source_language="英语",
        target_language="中文",
        batch_chars=500,
        batch_items=1,
        concurrency=2,
        retries=2,
        overwrite=True,
        base_url="https://unused.invalid/v1",
        api_key="fake",
        model="hy3",
    )


@pytest.mark.asyncio
async def test_end_to_end_and_second_run_uses_cache(sample_srt_path: Path, tmp_path: Path) -> None:
    cache_path = tmp_path / "cache.db"
    output = tmp_path / "translated.srt"
    config = make_config(sample_srt_path, output)
    provider = FakeProvider()
    with TranslationCache(cache_path) as cache:
        service = TranslationService(provider, cache=cache, retry_base_delay=0)
        report = await service.translate(config)
        assert report.cue_count == 3
        assert report.api_batches == 3
        assert provider.analysis_calls == 1
        assert provider.translation_calls == 3

        output.unlink()
        second_provider = FakeProvider()
        second_service = TranslationService(second_provider, cache=cache, retry_base_delay=0)
        second = await second_service.translate(config)
        assert second.cache_hits == 3
        assert second_provider.calls == 0

    source = read_srt(sample_srt_path)
    translated = read_srt(output)
    assert [cue.original_index for cue in translated.cues] == [cue.original_index for cue in source.cues]
    assert [cue.time for cue in translated.cues] == [cue.time for cue in source.cues]


@pytest.mark.asyncio
async def test_retry_on_temporary_provider_failure(sample_srt_path: Path, tmp_path: Path) -> None:
    config = make_config(sample_srt_path, tmp_path / "out.srt")
    config.batch_items = 3
    provider = FakeProvider(fail_translation_calls=1)
    with TranslationCache(tmp_path / "cache.db") as cache:
        report = await TranslationService(
            provider, cache=cache, retry_base_delay=0
        ).translate(config)
    assert report.retries == 1
    assert report.api_batches == 1


def test_dry_run_needs_no_api(sample_srt_path: Path, tmp_path: Path) -> None:
    config = AppConfig(
        input_path=sample_srt_path,
        output_path=tmp_path / "out.srt",
        target_language="中文",
        dry_run=True,
        batch_chars=500,
        batch_items=2,
    )
    plan = build_dry_run_plan(config)
    assert plan["cues"] == 3
    assert plan["batches"] == 2

