import json

import httpx
import pytest

from dnscope.config import Settings
from dnscope.schemas.common import AgentStatus, RiskLevel
from dnscope.schemas.findings import DNSFinding
from dnscope.schemas.scoring import RuleHit, ScoreResult
from dnscope.supervisor.openrouter_explainer import OpenRouterExplainer


def _sample_score() -> ScoreResult:
    return ScoreResult(
        score=20,
        risk_level=RiskLevel.LOW,
        rule_hits=[
            RuleHit(
                rule_id="NO_MX_RECORDS",
                description="No MX records found",
                points=10,
                evidence_refs=["dns:mx"],
            )
        ],
        total_points_before_clamp=10,
    )


def _sample_dns() -> DNSFinding:
    return DNSFinding(status=AgentStatus.OK, a_records=["93.184.216.34"])


async def test_openrouter_explainer_success() -> None:
    captured: dict[str, object] = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("Authorization")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {"narrative": "Example.com has low risk with score 20/100."}
                            )
                        }
                    }
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        explainer = OpenRouterExplainer(
            api_key="sk-or-test-key",
            model="google/gemini-2.5-flash-lite",
            client=client,
        )
        result = await explainer.explain("example.com", _sample_dns(), None, None, _sample_score())

    assert result == "Example.com has low risk with score 20/100."
    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["auth"] == "Bearer sk-or-test-key"


async def test_openrouter_explainer_strips_markdown_fence() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '```json\n{"narrative": "Clean fenced output."}\n```'
                        }
                    }
                ]
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        explainer = OpenRouterExplainer(api_key="sk-or-test-key", client=client)
        result = await explainer.explain("example.com", _sample_dns(), None, None, _sample_score())

    assert result == "Clean fenced output."


async def test_openrouter_explainer_missing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(
        "dnscope.supervisor.openrouter_explainer.Settings",
        lambda: Settings(openrouter_api_key=None),
    )
    explainer = OpenRouterExplainer(api_key=None)
    result = await explainer.explain("example.com", _sample_dns(), None, None, _sample_score())
    assert result == "Narrative unavailable: OPENROUTER_API_KEY not set"


async def test_openrouter_explainer_http_error_masks_key() -> None:
    secret = "sk-or-super-secret-leak-check"

    async def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"Connection failed with key {secret}", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        explainer = OpenRouterExplainer(api_key=secret, client=client)
        result = await explainer.explain("example.com", _sample_dns(), None, None, _sample_score())

    assert result.startswith("Narrative unavailable: ConnectError:")
    assert secret not in result
    assert "***" in result


async def test_openrouter_explainer_malformed_response() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": "not json"}}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        explainer = OpenRouterExplainer(api_key="sk-or-test-key", client=client)
        result = await explainer.explain("example.com", _sample_dns(), None, None, _sample_score())

    assert result == "Narrative unavailable: malformed response"


async def test_openrouter_explainer_truncates_long_narrative() -> None:
    long_text = "A" * 2500

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps({"narrative": long_text})}}]},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        explainer = OpenRouterExplainer(api_key="sk-or-test-key", client=client)
        result = await explainer.explain("example.com", _sample_dns(), None, None, _sample_score())

    assert len(result) == 2003
    assert result.endswith("...")

