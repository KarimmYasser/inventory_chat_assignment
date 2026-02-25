"""
Core chat service – orchestrates LLM calls, session memory, and SQL extraction.
"""

import re
import time
from typing import Any, Dict, List, Optional

from openai import OpenAI

from app.config import Settings
from app.models import ChatResponse, TokenUsage
from app.providers import get_llm_client
from app.schema import get_system_prompt


# ---------------------------------------------------------------------------
# Session store (in-memory, per-process)
# ---------------------------------------------------------------------------

class SessionStore:
    """Simple in-memory conversation history keyed by session_id."""

    def __init__(self) -> None:
        self._sessions: Dict[str, List[Dict[str, str]]] = {}

    def get(self, session_id: str) -> List[Dict[str, str]]:
        """Return the message history for *session_id*, creating it if new."""
        if session_id not in self._sessions:
            self._sessions[session_id] = []
        return self._sessions[session_id]

    def clear(self, session_id: str) -> None:
        """Remove all history for a session."""
        self._sessions.pop(session_id, None)


# Module-level singleton
session_store = SessionStore()


# ---------------------------------------------------------------------------
# SQL extraction
# ---------------------------------------------------------------------------

_SQL_TAG_RE = re.compile(
    r"\[SQL\]\s*(.*?)\s*\[/SQL\]",
    re.DOTALL | re.IGNORECASE,
)


def extract_sql(text: str) -> Optional[str]:
    """
    Pull the first SQL block wrapped in ``[SQL]...[/SQL]`` tags.

    Returns ``None`` if no tagged block is found.
    """
    match = _SQL_TAG_RE.search(text)
    if match:
        return match.group(1).strip()
    return None


def strip_sql_tags(text: str) -> str:
    """Remove ``[SQL]...[/SQL]`` blocks from the text to get the pure
    natural-language portion of the answer."""
    return _SQL_TAG_RE.sub("", text).strip()


# ---------------------------------------------------------------------------
# Chat function
# ---------------------------------------------------------------------------

def chat(
    session_id: str,
    message: str,
    context: Optional[Dict[str, Any]],
    settings: Settings,
    client: Optional[OpenAI] = None,
) -> ChatResponse:
    """
    Send the user's *message* to the LLM and return a structured
    ``ChatResponse`` containing the natural-language answer, the
    extracted SQL query, token usage, and latency.

    Parameters
    ----------
    session_id : str
        Identifies the conversation for multi-turn memory.
    message : str
        The user's question.
    context : dict | None
        Optional extra context forwarded from the request body.
    settings : Settings
        Application configuration.
    client : OpenAI | None
        LLM client override (useful for testing).  When ``None`` a client
        is created from *settings*.
    """
    if client is None:
        client = get_llm_client(settings)

    # Build messages list
    history = session_store.get(session_id)
    system_prompt = get_system_prompt()

    messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]

    # If context is provided, append it as additional system context
    if context:
        context_str = "\n".join(f"{k}: {v}" for k, v in context.items())
        messages.append(
            {"role": "system", "content": f"Additional context:\n{context_str}"}
        )

    # Append conversation history
    messages.extend(history)

    # Append current user message
    messages.append({"role": "user", "content": message})

    # Call the LLM
    start = time.perf_counter()
    try:
        completion = client.chat.completions.create(
            model=settings.MODEL_NAME,
            messages=messages,  # type: ignore[arg-type]
            temperature=0.2,
        )
        elapsed_ms = int((time.perf_counter() - start) * 1000)

        raw_answer = completion.choices[0].message.content or ""
        usage = completion.usage

        # Extract SQL and clean the natural-language answer
        sql_query = extract_sql(raw_answer)
        natural_language_answer = strip_sql_tags(raw_answer)

        # Persist to session history
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant", "content": raw_answer})

        return ChatResponse(
            natural_language_answer=natural_language_answer,
            sql_query=sql_query,
            token_usage=TokenUsage(
                prompt_tokens=usage.prompt_tokens if usage else 0,
                completion_tokens=usage.completion_tokens if usage else 0,
                total_tokens=usage.total_tokens if usage else 0,
            ),
            latency_ms=elapsed_ms,
            provider=settings.PROVIDER,
            model=settings.MODEL_NAME,
            status="ok",
        )

    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return ChatResponse(
            natural_language_answer="",
            sql_query=None,
            token_usage=TokenUsage(
                prompt_tokens=0, completion_tokens=0, total_tokens=0
            ),
            latency_ms=elapsed_ms,
            provider=settings.PROVIDER,
            model=settings.MODEL_NAME,
            status="error",
            error_message=str(exc),
        )
