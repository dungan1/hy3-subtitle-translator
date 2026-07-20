from __future__ import annotations

from typing import Any

from ..errors import ProviderConfigurationError, ProviderError
from ..models import ProviderResponse, TokenUsage


class Hy3Provider:
    """OpenAI-compatible provider; base URL, key and model are supplied by the user."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str = "hy3",
        timeout: float = 120.0,
        enable_reasoning_parameter: bool = False,
        client: Any | None = None,
    ) -> None:
        self.model = model
        self.enable_reasoning_parameter = enable_reasoning_parameter
        if client is not None:
            self.client = client
            return
        try:
            from openai import AsyncOpenAI
        except ImportError as exc:
            raise ProviderConfigurationError(
                "缺少 openai 依赖，请执行 pip install -e ."
            ) from exc
        self.client = AsyncOpenAI(
            base_url=base_url,
            api_key=api_key,
            timeout=timeout,
            max_retries=0,
        )

    async def complete(self, messages: list[dict[str, str]]) -> ProviderResponse:
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.9,
            "top_p": 1.0,
        }
        if self.enable_reasoning_parameter:
            kwargs["extra_body"] = {
                "chat_template_kwargs": {"reasoning_effort": "no_think"}
            }
        try:
            response = await self.client.chat.completions.create(**kwargs)
        except Exception as exc:
            status_code = getattr(exc, "status_code", None)
            retryable = status_code in {408, 409, 429} or (
                isinstance(status_code, int) and status_code >= 500
            )
            if status_code is None:
                retryable = True
            raise ProviderError(
                f"OpenAI 兼容 API 调用失败：{type(exc).__name__}: {exc}",
                retryable=retryable,
            ) from exc
        choices = getattr(response, "choices", None)
        if not choices:
            raise ProviderError("API 响应没有 choices", retryable=True)
        content = getattr(choices[0].message, "content", None)
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("API 响应内容为空", retryable=True)
        raw_usage = getattr(response, "usage", None)
        usage = None
        if raw_usage is not None:
            usage = TokenUsage(
                prompt_tokens=int(getattr(raw_usage, "prompt_tokens", 0) or 0),
                completion_tokens=int(getattr(raw_usage, "completion_tokens", 0) or 0),
                total_tokens=int(getattr(raw_usage, "total_tokens", 0) or 0),
            )
        return ProviderResponse(
            content=content,
            usage=usage,
            request_id=getattr(response, "_request_id", None),
        )
