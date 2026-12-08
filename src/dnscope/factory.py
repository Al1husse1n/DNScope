import logging

from dnscope.config import Settings
from dnscope.supervisor.agent import SupervisorAgent
from dnscope.supervisor.explainer import Explainer, NullExplainer
from dnscope.supervisor.gemini_explainer import GeminiExplainer
from dnscope.supervisor.openrouter_explainer import OpenRouterExplainer

logger = logging.getLogger("dnscope.factory")


def build_supervisor(settings: Settings) -> SupervisorAgent:
    """Select OpenRouterExplainer, GeminiExplainer, or NullExplainer from settings.

    Logs which explainer was selected at INFO level (never logging any API key).
    """
    explainer: Explainer
    if settings.openrouter_api_key and settings.openrouter_api_key.strip():
        logger.info(
            "Selected explainer: OpenRouterExplainer (model=%s)",
            settings.openrouter_model,
        )
        explainer = OpenRouterExplainer(
            api_key=settings.openrouter_api_key,
            model=settings.openrouter_model,
        )
    elif settings.gemini_api_key and settings.gemini_api_key.strip():
        logger.info(
            "Selected explainer: GeminiExplainer (model=%s)",
            settings.gemini_model,
        )
        explainer = GeminiExplainer(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )
    else:
        logger.info(
            "Selected explainer: NullExplainer (OPENROUTER_API_KEY / GEMINI_API_KEY not configured)"
        )
        explainer = NullExplainer()

    return SupervisorAgent(explainer=explainer)
