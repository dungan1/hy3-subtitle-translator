from __future__ import annotations

from ..models import SubtitleCue, TranslationBatch, TranslationItem
from ..util.hashing import sha256_text

PLANNER_VERSION = "planner-v1"


def plan_batches(
    pending_cues: list[SubtitleCue],
    *,
    all_cues: list[SubtitleCue],
    batch_chars: int,
    batch_items: int,
    context_before: int,
    context_after: int,
) -> list[TranslationBatch]:
    if not pending_cues:
        return []
    groups: list[list[SubtitleCue]] = []
    current: list[SubtitleCue] = []
    current_chars = 0
    for cue in pending_cues:
        cost = len(cue.source_text) + len(cue.uid) + 32
        is_discontinuous = bool(current and cue.order != current[-1].order + 1)
        if current and (
            is_discontinuous
            or current_chars + cost > batch_chars
            or len(current) >= batch_items
        ):
            groups.append(current)
            current = []
            current_chars = 0
        current.append(cue)
        current_chars += cost
    if current:
        groups.append(current)

    order_to_cue = {cue.order: cue for cue in all_cues}
    batches: list[TranslationBatch] = []
    for group in groups:
        first_order = group[0].order
        last_order = group[-1].order
        before = [
            order_to_cue[order]
            for order in range(max(0, first_order - context_before), first_order)
            if order in order_to_cue
        ]
        after = [
            order_to_cue[order]
            for order in range(last_order + 1, last_order + 1 + context_after)
            if order in order_to_cue
        ]
        batch_key = f"{group[0].uid}:{group[-1].uid}:{PLANNER_VERSION}"
        batches.append(
            TranslationBatch(
                batch_id=sha256_text(batch_key)[:16],
                context_before=[TranslationItem(cue.uid, cue.source_text) for cue in before],
                targets=[TranslationItem(cue.uid, cue.source_text) for cue in group],
                context_after=[TranslationItem(cue.uid, cue.source_text) for cue in after],
                estimated_chars=sum(len(cue.source_text) for cue in group),
            )
        )
    return batches
