from __future__ import annotations

import json
from pathlib import Path

import pytest

from hy3_subtitle.models import ProviderResponse


SAMPLE_SRT = """1
00:00:01,000 --> 00:00:02,500
Hello, <i>world</i>!

2
00:00:03,000 --> 00:00:05,000
This is line one.
This is line two.

3
00:00:05,100 --> 00:00:06,000
Goodbye.
"""


@pytest.fixture
def sample_srt_path(tmp_path: Path) -> Path:
    path = tmp_path / "sample.srt"
    path.write_text(SAMPLE_SRT, encoding="utf-8")
    return path


class FakeProvider:
    def __init__(self, *, fail_translation_calls: int = 0) -> None:
        self.calls = 0
        self.analysis_calls = 0
        self.translation_calls = 0
        self.fail_translation_calls = fail_translation_calls
        self.max_in_flight = 0
        self._in_flight = 0

    async def complete(self, messages: list[dict[str, str]]) -> ProviderResponse:
        self.calls += 1
        system = messages[0]["content"]
        if "分析器" in system:
            self.analysis_calls += 1
            return ProviderResponse(
                content=json.dumps(
                    {
                        "source_language": "英语",
                        "domain": "测试字幕",
                        "audience": "普通观众",
                        "tone": "neutral",
                        "glossary": {},
                        "constraints": [],
                    },
                    ensure_ascii=False,
                )
            )
        self.translation_calls += 1
        if self.fail_translation_calls > 0:
            self.fail_translation_calls -= 1
            from hy3_subtitle.errors import ProviderError

            raise ProviderError("temporary", retryable=True)
        payload = json.loads(messages[1]["content"])
        # Deliberately return reverse order; the application must restore target order.
        translations = [
            {"id": item["id"], "text": f"译文：{item['text']}"}
            for item in reversed(payload["targets"])
        ]
        return ProviderResponse(content=json.dumps({"translations": translations}, ensure_ascii=False))

