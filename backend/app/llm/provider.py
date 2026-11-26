from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import get_settings


def _build(model_name: str, timeout: int = 45, retries: int = 1) -> ChatGoogleGenerativeAI:
    s = get_settings()
    return ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=s.google_api_key,
        temperature=s.temperature,
        max_retries=retries,
        timeout=timeout,
    )


def get_llm() -> ChatGoogleGenerativeAI:
    return _build(get_settings().model_name)


def get_structured_llm(schema):
    """Structured-output model with an automatic fallback if the main model is overloaded."""
    s = get_settings()
    if not s.fallback_model_name:
        return _build(s.model_name).with_structured_output(schema)
    # With a fallback available, the main model gets a short leash so a stuck call fails over fast.
    primary = _build(s.model_name, timeout=20, retries=0).with_structured_output(schema)
    fallback = _build(s.fallback_model_name).with_structured_output(schema)
    return primary.with_fallbacks([fallback])


def get_agent_model() -> ChatGoogleGenerativeAI:
    """Main chat model for the agent (it needs tool calling, so no structured-output wrapper)."""
    s = get_settings()
    if s.fallback_model_name:
        return _build(s.model_name, timeout=30, retries=0)  # chat turns with tools can take longer
    return _build(s.model_name)


def get_agent_fallback_model() -> ChatGoogleGenerativeAI | None:
    name = get_settings().fallback_model_name
    return _build(name) if name else None