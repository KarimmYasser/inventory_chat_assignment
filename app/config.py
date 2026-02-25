"""
Application configuration loaded from environment variables.
"""

from typing import Literal, Optional

from pydantic import model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Configuration for the Inventory Chatbot service."""

    PROVIDER: Literal["openai", "azure", "gemini", "local"] = "openai"
    MODEL_API_KEY: str = ""
    MODEL_NAME: str = "gpt-4o-mini"  # For Gemini, use e.g. "gemini-2.0-flash"

    # Azure-only
    AZURE_ENDPOINT: Optional[str] = None
    AZURE_API_VERSION: str = "2024-02-15-preview"

    # Local LLM (LM Studio, Ollama, etc.)
    LOCAL_BASE_URL: str = "http://localhost:1234/v1"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @model_validator(mode="after")
    def _validate_azure_fields(self) -> "Settings":
        if self.PROVIDER == "azure":
            if not self.AZURE_ENDPOINT:
                raise ValueError(
                    "AZURE_ENDPOINT is required when PROVIDER is 'azure'"
                )
        return self


settings = Settings()
