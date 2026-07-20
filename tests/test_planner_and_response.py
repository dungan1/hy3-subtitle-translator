from __future__ import annotations

import json

import pytest

from hy3_subtitle.errors import ResponseValidationError
from hy3_subtitle.models import SubtitleCue, TimeRange, TranslationBatch, TranslationItem
from hy3_subtitle.translation.planner import plan_batches
from hy3_subtitle.translation.response import parse_translation_response


def make_cues(count: int) -> list[SubtitleCue]:
    return [
        SubtitleCue(
            uid=f"cue-{index + 1:06d}",
            original_index=str(index + 1),
            order=index,
            time=TimeRange(index * 1000, index * 1000 + 900),
            source_lines=["x" * 80],
        )
        for index in range(count)
    ]


def test_planner_covers_every_target_once_and_adds_context() -> None:
    cues = make_cues(7)
    batches = plan_batches(
        cues,
        all_cues=cues,
        batch_chars=500,
        batch_items=3,
        context_before=2,
        context_after=1,
    )
    target_ids = [item.id for batch in batches for item in batch.targets]
    assert target_ids == [cue.uid for cue in cues]
    assert len(batches) == 3
    assert batches[1].context_before[-1].id == "cue-000003"
    assert batches[1].context_after[0].id == "cue-000007"


def test_response_reorders_and_strips_code_fence() -> None:
    batch = TranslationBatch(
        batch_id="b",
        context_before=[],
        targets=[TranslationItem("a", "one"), TranslationItem("b", "two")],
        context_after=[],
        estimated_chars=6,
    )
    content = "```json\n" + json.dumps(
        {"translations": [{"id": "b", "text": "二"}, {"id": "a", "text": "一"}]},
        ensure_ascii=False,
    ) + "\n```"
    result = parse_translation_response(content, batch)
    assert [item.id for item in result] == ["a", "b"]


@pytest.mark.parametrize(
    "payload",
    [
        {"translations": [{"id": "a", "text": "一"}]},
        {"translations": [{"id": "a", "text": "一"}, {"id": "x", "text": "x"}]},
        {"translations": [{"id": "a", "text": ""}, {"id": "b", "text": "二"}]},
    ],
)
def test_response_rejects_incomplete_or_invalid_ids(payload: dict) -> None:
    batch = TranslationBatch(
        batch_id="b",
        context_before=[],
        targets=[TranslationItem("a", "one"), TranslationItem("b", "two")],
        context_after=[],
        estimated_chars=6,
    )
    with pytest.raises(ResponseValidationError):
        parse_translation_response(json.dumps(payload), batch)


def test_response_rejects_lost_subtitle_tag() -> None:
    batch = TranslationBatch(
        batch_id="b",
        context_before=[],
        targets=[TranslationItem("a", "<i>Hello</i>")],
        context_after=[],
        estimated_chars=12,
    )
    payload = {"translations": [{"id": "a", "text": "你好"}]}
    with pytest.raises(ResponseValidationError):
        parse_translation_response(json.dumps(payload, ensure_ascii=False), batch)

