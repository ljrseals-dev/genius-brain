"""STUB ModelProvider: deterministic, scripted, no network."""

from __future__ import annotations

from typing import Sequence

from genius_brain.ports.model_provider import ModelRequest, ModelResponse


class StubExhaustedError(RuntimeError):
    pass


class ScriptedStubProvider:
    """STUB. Stands in for a Minico-class local or DeepSeek-class remote model."""

    def __init__(self, responses: Sequence[ModelResponse], name: str = "minico-stub") -> None:
        self.name = name
        self._responses = list(responses)
        self.calls: list[ModelRequest] = []

    def complete(self, request: ModelRequest) -> ModelResponse:
        self.calls.append(request)
        if not self._responses:
            raise StubExhaustedError("scripted responses exhausted")
        nxt = self._responses.pop(0)
        return ModelResponse(
            text=nxt.text,
            tokens_used=min(nxt.tokens_used, request.max_tokens),
            finish_reason=nxt.finish_reason,
            metadata=dict(nxt.metadata),
        )
