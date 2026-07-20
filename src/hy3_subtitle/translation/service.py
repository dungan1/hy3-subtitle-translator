from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Callable

from ..config import AppConfig
from ..errors import ProviderError, ResponseValidationError
from ..glossary import load_glossary
from ..models import (
    ProviderResponse,
    SubtitleDocument,
    TokenUsage,
    TranslationBatch,
    TranslationBrief,
    TranslationReport,
)
from ..providers.base import TranslationProvider
from ..srt.parser import read_srt
from ..srt.validator import validate_translated_document
from ..srt.writer import write_srt_atomic
from ..storage.cache import TranslationCache
from ..storage.checkpoint import Checkpoint
from ..util.hashing import sha256_text
from .planner import plan_batches
from .prompts import (
    ANALYSIS_PROMPT_VERSION,
    TRANSLATION_PROMPT_VERSION,
    build_analysis_messages,
    build_translation_messages,
)
from .response import parse_analysis_response, parse_translation_response
from .scheduler import TranslationScheduler

ProgressCallback = Callable[[int, int, str], None]


def _analysis_sample(document: SubtitleDocument, limit: int = 12_000) -> str:
    texts = [cue.source_text for cue in document.cues]
    joined = "\n".join(texts)
    if len(joined) <= limit:
        return joined
    segment = limit // 3
    middle_start = max(0, len(joined) // 2 - segment // 2)
    return "\n".join(
        [joined[:segment], joined[middle_start : middle_start + segment], joined[-segment:]]
    )


def _brief_hash(brief: TranslationBrief) -> str:
    return sha256_text(json.dumps(brief.to_dict(), ensure_ascii=False, sort_keys=True))


def _translation_cache_key(
    *,
    source_hash: str,
    config_hash: str,
    brief_hash: str,
    uid: str,
    source_text: str,
) -> str:
    return sha256_text("\0".join([source_hash, config_hash, brief_hash, uid, source_text]))


class TranslationService:
    def __init__(
        self,
        provider: TranslationProvider,
        *,
        cache: TranslationCache,
        progress: ProgressCallback | None = None,
        retry_base_delay: float = 1.0,
    ) -> None:
        self.provider = provider
        self.cache = cache
        self.progress = progress or (lambda completed, total, message: None)
        self.retry_base_delay = retry_base_delay

    async def _get_brief(
        self,
        document: SubtitleDocument,
        config: AppConfig,
        glossary: dict[str, str],
    ) -> TranslationBrief:
        analysis_key = sha256_text(
            json.dumps(
                {
                    "source_sha256": document.source_sha256,
                    "source_language": config.source_language,
                    "target_language": config.target_language,
                    "context": config.context,
                    "style": config.style,
                    "glossary": dict(sorted(glossary.items())),
                    "model": config.model,
                    "version": ANALYSIS_PROMPT_VERSION,
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )
        cached = self.cache.get_brief(analysis_key)
        if cached is not None:
            return cached
        messages = build_analysis_messages(
            _analysis_sample(document),
            source_language=config.source_language,
            target_language=config.target_language,
            background=config.context,
            style=config.style,
            glossary=glossary,
        )
        try:
            response = await self.provider.complete(messages)
            brief = parse_analysis_response(
                response.content,
                source_language=config.source_language,
                target_language=config.target_language,
                fallback_style=config.style,
                user_glossary=glossary,
            )
        except (ProviderError, ResponseValidationError):
            if config.source_language is None:
                raise
            brief = TranslationBrief(
                source_language=config.source_language,
                target_language=config.target_language,
                domain=config.context or None,
                tone=config.style,
                glossary=glossary,
            )
        self.cache.put_brief(analysis_key, brief)
        return brief

    async def translate(self, config: AppConfig) -> TranslationReport:
        config.normalized()
        config.validate(require_provider=False)
        glossary = load_glossary(config.glossary_path)
        document = read_srt(config.input_path)
        brief = await self._get_brief(document, config, glossary)
        config_hash = config.translation_hash(glossary, TRANSLATION_PROMPT_VERSION)
        brief_hash = _brief_hash(brief)
        job_hash = sha256_text(config_hash + brief_hash)
        checkpoint_path = Path(str(config.output_path) + ".hy3-progress.json")
        checkpoint = Checkpoint(
            checkpoint_path,
            source_sha256=document.source_sha256,
            config_hash=job_hash,
            enabled=config.resume,
        )
        resolved = checkpoint.load()
        cache_hits = 0
        for cue in document.cues:
            if cue.uid in resolved:
                continue
            cache_key = _translation_cache_key(
                source_hash=document.source_sha256,
                config_hash=config_hash,
                brief_hash=brief_hash,
                uid=cue.uid,
                source_text=cue.source_text,
            )
            translated = self.cache.get_translation(cache_key)
            if translated is not None:
                resolved[cue.uid] = translated
                cache_hits += 1

        pending = [cue for cue in document.cues if cue.uid not in resolved]
        batches = plan_batches(
            pending,
            all_cues=document.cues,
            batch_chars=config.batch_chars,
            batch_items=config.batch_items,
            context_before=config.context_before,
            context_after=config.context_after,
        )
        scheduler = TranslationScheduler(
            concurrency=config.concurrency,
            retries=config.retries,
            base_delay=self.retry_base_delay,
        )
        usage = TokenUsage()
        api_batches = 0
        self.progress(len(resolved), len(document.cues), "开始翻译")

        async def translate_once(
            batch: TranslationBatch,
        ) -> tuple[ProviderResponse, list]:
            messages = build_translation_messages(
                batch,
                brief=brief,
                background=config.context,
                instruction=config.instruction,
            )
            response = await self.provider.complete(messages)
            return response, parse_translation_response(response.content, batch)

        async for batch, response, results, _attempts in scheduler.run(batches, translate_once):
            api_batches += 1
            if response.usage:
                usage.prompt_tokens += response.usage.prompt_tokens
                usage.completion_tokens += response.usage.completion_tokens
                usage.total_tokens += response.usage.total_tokens
            source_by_id = {item.id: item.text for item in batch.targets}
            for result in results:
                resolved[result.id] = result.text
                cache_key = _translation_cache_key(
                    source_hash=document.source_sha256,
                    config_hash=config_hash,
                    brief_hash=brief_hash,
                    uid=result.id,
                    source_text=source_by_id[result.id],
                )
                self.cache.put_translation(cache_key, source_by_id[result.id], result.text)
            checkpoint.save(resolved)
            self.progress(len(resolved), len(document.cues), f"完成批次 {batch.batch_id}")

        if set(resolved) != {cue.uid for cue in document.cues}:
            raise ResponseValidationError("翻译完成后仍有字幕缺失")
        translated_document = deepcopy(document)
        for cue in translated_document.cues:
            cue.translated_lines = [
                line.strip() for line in resolved[cue.uid].split("\n") if line.strip()
            ]
        warnings = list(document.warnings)
        warnings.extend(validate_translated_document(document, translated_document))
        newline = (
            document.newline
            if config.newline == "auto"
            else "\n" if config.newline == "lf" else "\r\n"
        )
        assert config.output_path is not None
        write_srt_atomic(
            translated_document,
            config.output_path,
            encoding=config.output_encoding,
            newline=newline,
            bilingual=config.bilingual,
            overwrite=config.overwrite,
        )
        checkpoint.complete()
        return TranslationReport(
            output_path=config.output_path,
            cue_count=len(document.cues),
            batch_count=len(batches),
            api_batches=api_batches,
            cache_hits=cache_hits,
            retries=scheduler.retry_count,
            warnings=warnings,
            usage=usage,
        )


def build_dry_run_plan(config: AppConfig) -> dict[str, int | str]:
    config.normalized()
    config.validate(require_provider=False)
    document = read_srt(config.input_path)
    batches = plan_batches(
        document.cues,
        all_cues=document.cues,
        batch_chars=config.batch_chars,
        batch_items=config.batch_items,
        context_before=config.context_before,
        context_after=config.context_after,
    )
    return {
        "cues": len(document.cues),
        "characters": sum(len(cue.source_text) for cue in document.cues),
        "batches": len(batches),
        "output": str(config.output_path),
    }

