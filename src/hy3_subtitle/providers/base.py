from __future__ import annotations

from typing import Protocol

from ..models import ProviderResponse


class TranslationProvider(Protocol):
    async def complete(self, messages: list[dict[str, str]]) -> ProviderResponse:
        """Complete a chat request and return raw text."""

