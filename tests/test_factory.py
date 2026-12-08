import logging

import pytest

from dnscope.config import Settings
from dnscope.factory import build_supervisor
from dnscope.supervisor.explainer import NullExplainer
from dnscope.supervisor.gemini_explainer import GeminiExplainer
from dnscope.supervisor.openrouter_explainer import OpenRouterExplainer


# 1. NullExplainer when neither openrouter_api_key nor gemini_api_key is set
def test_factory_null_explainer_when_no_key() -> None:
    settings = Settings(openrouter_api_key=None, gemini_api_key=None)
    supervisor = build_supervisor(settings)
    assert isinstance(supervisor._explainer, NullExplainer)


# 2. OpenRouterExplainer when openrouter_api_key is provided
def test_factory_openrouter_explainer_when_key_set() -> None:
    settings = Settings(openrouter_api_key="sk-or-v1-fake-secret-key", gemini_api_key=None)
    supervisor = build_supervisor(settings)
    assert isinstance(supervisor._explainer, OpenRouterExplainer)


# 3. OpenRouterExplainer takes priority over GeminiExplainer when both are set
def test_factory_prefers_openrouter_over_gemini() -> None:
    settings = Settings(
        openrouter_api_key="sk-or-v1-fake-secret-key",
        gemini_api_key="fake-gemini-key",
    )
    supervisor = build_supervisor(settings)
    assert isinstance(supervisor._explainer, OpenRouterExplainer)


# 4. GeminiExplainer fallback when only gemini_api_key is provided
def test_factory_gemini_explainer_when_key_set() -> None:
    settings = Settings(openrouter_api_key=None, gemini_api_key="fake-secret-key-12345")
    supervisor = build_supervisor(settings)
    assert isinstance(supervisor._explainer, GeminiExplainer)


# 5. Factory does not log either api_key
def test_factory_never_logs_api_key(caplog: pytest.LogCaptureFixture) -> None:
    or_secret = "sk-or-v1-super-secret-openrouter-99999"
    gem_secret = "super-secret-gemini-key-99999"
    settings = Settings(openrouter_api_key=or_secret, gemini_api_key=gem_secret)
    with caplog.at_level(logging.INFO, logger="dnscope.factory"):
        build_supervisor(settings)

    for record in caplog.records:
        assert or_secret not in record.message
        assert or_secret not in str(record.__dict__)
        assert gem_secret not in record.message
        assert gem_secret not in str(record.__dict__)
