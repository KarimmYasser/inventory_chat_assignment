"""
Pydantic request / response models for the Chat API.
"""

from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Incoming chat request body."""

    session_id: str
    message: str
    context: Optional[Dict[str, Any]] = Field(default=None)


class TokenUsage(BaseModel):
    """Token consumption breakdown."""

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class ChatResponse(BaseModel):
    """Structured response returned by POST /api/chat."""

    natural_language_answer: str
    sql_query: Optional[str] = None
    token_usage: TokenUsage
    latency_ms: int
    provider: Literal["openai", "azure", "gemini", "local"]
    model: str
    status: Literal["ok", "error"] = "ok"
    error_message: Optional[str] = None
