import json
from typing import Any

import httpx

from dnscope.config import Settings
from dnscope.schemas.findings import DNSFinding, RegistrationFinding, ReputationFinding
from dnscope.schemas.scoring import ScoreResult
from dnscope.supervisor.prompts import (
    build_response_schema,
    build_system_instruction,
    build_user_message,
)

OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"


def _strip_code_fence(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if len(lines) >= 2 and lines[-1].strip() == "```":
            return "\n".join(lines[1:-1]).strip()
    return stripped


class OpenRouterExplainer:
    """Explainer implementation backed by OpenRouter's OpenAI-compatible API."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        client: httpx.AsyncClient | None = None,
        timeout: float = 30.0,
    ) -> None:
        settings = Settings()
        resolved_key = api_key if api_key is not None else settings.openrouter_api_key
        self._model = model if model is not None else settings.openrouter_model
        self._api_key = resolved_key.strip() if isinstance(resolved_key, str) else None
        self._client = client
        self._timeout = timeout
        self._available = bool(self._api_key)

    def __repr__(self) -> str:
        return f"OpenRouterExplainer(model={self._model!r}, available={self._available!r})"

    async def explain(
        self,
        domain: str,
        dns: DNSFinding | None,
        registration: RegistrationFinding | None,
        reputation: ReputationFinding | None,
        score_result: ScoreResult,
    ) -> str:
        """Call OpenRouter chat completions with structured JSON output. Never raises."""
        if not self._available or not self._api_key:
            return "Narrative unavailable: OPENROUTER_API_KEY not set"

        system_instruction = build_system_instruction()
        user_message = build_user_message(domain, dns, registration, reputation, score_result)
        response_schema = build_response_schema()

        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_message},
            ],
            "temperature": 0.2,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "threat_narrative",
                    "strict": True,
                    "schema": {
                        **response_schema,
                        "additionalProperties": False,
                    },
                },
            },
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://dnscope.example.com",
            "X-Title": "dnscope",
        }

        try:
            if self._client is not None:
                resp = await self._client.post(OPENROUTER_CHAT_URL, headers=headers, json=payload)
            else:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.post(OPENROUTER_CHAT_URL, headers=headers, json=payload)
            resp.raise_for_status()
        except Exception as exc:
            err_msg = str(exc)
            if self._api_key and self._api_key in err_msg:
                err_msg = err_msg.replace(self._api_key, "***")
            return f"Narrative unavailable: {type(exc).__name__}: {err_msg}"

        try:
            body = resp.json()
            choices = body.get("choices")
            if not isinstance(choices, list) or not choices:
                return "Narrative unavailable: malformed response"
            message = choices[0].get("message")
            if not isinstance(message, dict):
                return "Narrative unavailable: malformed response"
            content = message.get("content")
            if not isinstance(content, str) or not content.strip():
                return "Narrative unavailable: malformed response"

            data = json.loads(_strip_code_fence(content))
            if not isinstance(data, dict):
                return "Narrative unavailable: malformed response"
            narrative = data.get("narrative")
            if not isinstance(narrative, str) or not narrative.strip():
                return "Narrative unavailable: malformed response"
        except Exception:
            return "Narrative unavailable: malformed response"

        if len(narrative) > 2000:
            narrative = narrative[:2000] + "..."

        return narrative

