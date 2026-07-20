from __future__ import annotations

from types import SimpleNamespace

import pytest

from hy3_subtitle.providers.hy3 import Hy3Provider


class FakeCompletions:
    def __init__(self) -> None:
        self.kwargs = None

    async def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))],
            usage=SimpleNamespace(prompt_tokens=1, completion_tokens=2, total_tokens=3),
            _request_id="request-1",
        )


@pytest.mark.asyncio
async def test_hy3_provider_uses_model_and_no_extension_by_default() -> None:
    completions = FakeCompletions()
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    provider = Hy3Provider(
        base_url="https://tokenhub.tencentmaas.com/v1",
        api_key="fake",
        model="hy3",
        client=client,
    )
    response = await provider.complete([{"role": "user", "content": "hello"}])
    assert completions.kwargs["model"] == "hy3"
    assert "extra_body" not in completions.kwargs
    assert response.usage is not None and response.usage.total_tokens == 3


@pytest.mark.asyncio
async def test_hy3_provider_can_enable_reasoning_extension() -> None:
    completions = FakeCompletions()
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    provider = Hy3Provider(
        base_url="https://tokenhub.tencentmaas.com/v1",
        api_key="fake",
        model="hy3",
        enable_reasoning_parameter=True,
        client=client,
    )
    await provider.complete([{"role": "user", "content": "hello"}])
    assert completions.kwargs["extra_body"] == {
        "chat_template_kwargs": {"reasoning_effort": "no_think"}
    }

