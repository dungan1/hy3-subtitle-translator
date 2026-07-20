from __future__ import annotations

import json
from typing import Any

from ..errors import ResponseValidationError
from ..models import TranslationBatch, TranslationBrief, TranslationResult
from ..srt.validator import validate_tag_preservation


def _load_json(content: str) -> dict[str, Any]:
    value = content.strip()
    if value.startswith("```") and value.endswith("```"):
        lines = value.splitlines()
        if len(lines) >= 3:
            value = "\n".join(lines[1:-1]).strip()
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as exc:
        raise ResponseValidationError(f"模型返回的内容不是合法 JSON：{exc.msg}") from exc
    if not isinstance(parsed, dict):
        raise ResponseValidationError("模型返回的 JSON 根节点必须是对象")
    return parsed


def parse_analysis_response(
    content: str,
    *,
    source_language: str | None,
    target_language: str,
    fallback_style: str,
    user_glossary: dict[str, str],
) -> TranslationBrief:
    payload = _load_json(content)
    detected = source_language or payload.get("source_language")
    if not isinstance(detected, str) or not detected.strip():
        raise ResponseValidationError("语言分析响应缺少 source_language")
    model_glossary = payload.get("glossary", {})
    if not isinstance(model_glossary, dict):
        model_glossary = {}
    glossary = {str(k): str(v) for k, v in model_glossary.items() if str(k).strip()}
    glossary.update(user_glossary)
    constraints = payload.get("constraints", [])
    if not isinstance(constraints, list):
        constraints = []
    return TranslationBrief(
        source_language=detected.strip(),
        target_language=target_language,
        domain=str(payload["domain"]) if payload.get("domain") else None,
        audience=str(payload["audience"]) if payload.get("audience") else None,
        tone=str(payload.get("tone") or fallback_style),
        glossary=glossary,
        constraints=[str(item) for item in constraints],
    )


def parse_translation_response(
    content: str, batch: TranslationBatch
) -> list[TranslationResult]:
    payload = _load_json(content)
    translations = payload.get("translations")
    if not isinstance(translations, list):
        raise ResponseValidationError("模型响应缺少 translations 数组")
    results: dict[str, str] = {}
    for item in translations:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise ResponseValidationError("translations 中存在无效条目")
        item_id = item["id"]
        text = item.get("text")
        if item_id in results:
            raise ResponseValidationError(f"模型返回重复 ID：{item_id}")
        if not isinstance(text, str) or not text.strip():
            raise ResponseValidationError(f"模型返回空译文：{item_id}")
        normalized = "\n".join(
            line.strip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
            if line.strip()
        )
        if not normalized:
            raise ResponseValidationError(f"模型返回空译文：{item_id}")
        results[item_id] = normalized

    expected = [item.id for item in batch.targets]
    if set(results) != set(expected):
        missing = sorted(set(expected) - set(results))
        extra = sorted(set(results) - set(expected))
        raise ResponseValidationError(f"模型返回 ID 不完整；缺失={missing}，额外={extra}")
    source_by_id = {item.id: item.text for item in batch.targets}
    ordered: list[TranslationResult] = []
    for item_id in expected:
        validate_tag_preservation(source_by_id[item_id], results[item_id])
        ordered.append(TranslationResult(id=item_id, text=results[item_id]))
    return ordered

