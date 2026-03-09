from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

import anthropic


@dataclass
class LlmGenerationRequest:
    """Container for a single text generation call."""

    system_prompt: str
    user_prompt: str
    temperature: float = 0.7
    max_tokens: int = 800


@dataclass
class LlmGenerationResult:
    """Standardized result of a text generation call."""

    text: str
    raw_response: Optional[object] = None


class LlmAgent:
    """
    Generic LLM agent abstraction backed by Anthropic.

    The agent is intentionally thin: it accepts a structured request and
    returns plain text. If no API key is configured, it falls back to a stub
    implementation so the rest of the app still works.
    """

    def __init__(self) -> None:
        # Prefer a generic LLM key, but also support Anthropic's standard env var.
        self.api_key = os.getenv("LLM_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
        # Default to a broadly available Claude model; can be overridden via env.
        # Haiku 3 is available to essentially all accounts and is cheap/fast.
        self.fallback_model = "claude-3-haiku-20240307"
        self.model_name = os.getenv("LLM_MODEL_NAME") or self.fallback_model

        self._client: Optional[anthropic.AsyncAnthropic] = None
        if self.api_key:
            # Async client so we can await calls from FastAPI endpoints.
            self._client = anthropic.AsyncAnthropic(api_key=self.api_key)

    async def generate(self, request: LlmGenerationRequest) -> LlmGenerationResult:
        """
        Run a single text generation request.

        If no API key is configured or the API call fails, a readable stub
        response is returned instead of raising, so the UI continues to work.
        """
        if not self._client:
            synthetic = (
                " [Stub LLM output]\n\n"
                "System instructions:\n"
                f"{request.system_prompt}\n\n"
                "User request:\n"
                f"{request.user_prompt}\n"
                "\n---\n"
                "No LLM API key was detected; configure ANTHROPIC_API_KEY or "
                "LLM_API_KEY to enable real generations."
            )
            return LlmGenerationResult(text=synthetic)

        async def _call_model(model_name: str):
            return await self._client.messages.create(
                model=model_name,
                max_tokens=request.max_tokens,
                temperature=request.temperature,
                system=request.system_prompt,
                messages=[
                    {
                        "role": "user",
                        "content": request.user_prompt,
                    }
                ],
            )

        try:
            try:
                response = await _call_model(self.model_name)
            except Exception as exc:
                # If the configured model isn't found, transparently retry with a
                # safe fallback model that most accounts have access to.
                if "not_found_error" in str(exc) and self.model_name != self.fallback_model:
                    response = await _call_model(self.fallback_model)
                else:
                    raise

            # Anthropic responses contain a list of content blocks; we join all text parts.
            parts = []
            for block in response.content:
                # In the SDK, blocks are objects with a `type` attribute.
                if getattr(block, "type", None) == "text":
                    parts.append(getattr(block, "text", "") or "")
            text = "".join(parts).strip()

            if not text:
                text = "[LLM returned an empty response.]"

            return LlmGenerationResult(text=text, raw_response=response)

        except Exception as exc:  # noqa: BLE001
            # Fall back to a descriptive stub so the UI still has something to render.
            fallback = (
                " [Stub LLM output due to API error]\n\n"
                f"Error while calling Anthropic: {exc}\n\n"
                "System instructions:\n"
                f"{request.system_prompt}\n\n"
                "User request:\n"
                f"{request.user_prompt}\n"
            )
            return LlmGenerationResult(text=fallback, raw_response=None)


