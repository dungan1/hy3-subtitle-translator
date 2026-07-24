"""Run a tiny live API smoke test without printing the API key.

This helper is intended for local development. It prefers HY3_API_KEY and can
fall back to the escaped Python snippet in the gitignored API.md supplied for
this project.
"""

from __future__ import annotations

import asyncio
import os
import re
from pathlib import Path

from hy3_subtitle.config import AppConfig
from hy3_subtitle.providers.hy3 import Hy3Provider
from hy3_subtitle.storage.cache import TranslationCache
from hy3_subtitle.translation.service import TranslationService


def load_key() -> str:
    key = os.getenv("HY3_API_KEY")
    if key:
        return key
    api_file = Path("API.md")
    if not api_file.exists():
        raise RuntimeError("请设置 HY3_API_KEY；或在项目根目录提供已被忽略的 API.md")
    text = api_file.read_text(encoding="utf-8")
    match = re.search(r'api\\_key\s*=\s*"([^"]+)"', text)
    if not match:
        match = re.search(r'api_key\s*=\s*"([^"]+)"', text)
    if not match:
        raise RuntimeError("无法从 API.md 中识别 api_key")
    return match.group(1)


async def main() -> None:
    key = load_key()
    base_url = os.getenv("HY3_BASE_URL", "https://tokenhub.tencentmaas.com/v1")
    model = os.getenv("HY3_MODEL", "hy3")
    config = AppConfig(
        input_path=Path("examples/demo_en.srt"),
        output_path=Path(".runtime/live_demo_zh.srt"),
        source_language="英语",
        target_language="简体中文",
        context="宏观经济学课程演示",
        style="spoken",
        overwrite=True,
        base_url=base_url,
        api_key=key,
        model=model,
        batch_items=10,
        batch_chars=2000,
        concurrency=1,
        retries=2,
    )
    provider = Hy3Provider(
        base_url=base_url,
        api_key=key,
        model=model,
        timeout=120,
    )
    with TranslationCache(Path(".runtime/live-cache.db")) as cache:
        report = await TranslationService(provider, cache=cache).translate(config)
    print(
        {
            "output": str(report.output_path),
            "cues": report.cue_count,
            "api_batches": report.api_batches,
            "retries": report.retries,
            "tokens": report.usage.total_tokens,
        }
    )


if __name__ == "__main__":
    asyncio.run(main())
