from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable

from ..errors import ProviderError, ResponseValidationError
from ..models import ProviderResponse, TranslationBatch, TranslationResult


TranslateOnce = Callable[
    [TranslationBatch], Awaitable[tuple[ProviderResponse, list[TranslationResult]]]
]


class TranslationScheduler:
    def __init__(
        self,
        *,
        concurrency: int,
        retries: int,
        base_delay: float = 1.0,
        max_delay: float = 30.0,
    ) -> None:
        self._semaphore = asyncio.Semaphore(concurrency)
        self.retries = retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.retry_count = 0

    async def _run_one(
        self, batch: TranslationBatch, translate_once: TranslateOnce
    ) -> tuple[TranslationBatch, ProviderResponse, list[TranslationResult], int]:
        attempt = 0
        while True:
            try:
                async with self._semaphore:
                    response, results = await translate_once(batch)
                return batch, response, results, attempt
            except ProviderError as exc:
                if not exc.retryable or attempt >= self.retries:
                    raise
            except ResponseValidationError:
                if attempt >= self.retries:
                    raise
            attempt += 1
            self.retry_count += 1
            delay = min(self.max_delay, self.base_delay * (2 ** (attempt - 1)))
            await asyncio.sleep(delay + random.uniform(0, min(0.5, delay / 2)))

    async def run(
        self,
        batches: list[TranslationBatch],
        translate_once: TranslateOnce,
    ):
        tasks = [asyncio.create_task(self._run_one(batch, translate_once)) for batch in batches]
        try:
            for task in asyncio.as_completed(tasks):
                yield await task
        except BaseException:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            raise

