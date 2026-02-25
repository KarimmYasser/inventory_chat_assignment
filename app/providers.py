"""
LLM provider factory – returns a configured OpenAI or AzureOpenAI client.
"""

from openai import AzureOpenAI, OpenAI

from app.config import Settings


def get_llm_client(settings: Settings) -> OpenAI:
    """
    Create and return the appropriate OpenAI SDK client based on the
    configured provider.

    Returns
    -------
    openai.OpenAI | openai.AzureOpenAI
        A client ready to call chat completions.
    """
    if settings.PROVIDER == "azure":
        return AzureOpenAI(
            api_key=settings.MODEL_API_KEY,
            azure_endpoint=settings.AZURE_ENDPOINT,  # type: ignore[arg-type]
            api_version=settings.AZURE_API_VERSION,
        )

    if settings.PROVIDER == "gemini":
        return OpenAI(
            api_key=settings.MODEL_API_KEY,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        )

    if settings.PROVIDER == "local":
        return OpenAI(
            api_key=settings.MODEL_API_KEY or "not-needed",
            base_url=settings.LOCAL_BASE_URL,
        )

    return OpenAI(api_key=settings.MODEL_API_KEY)
