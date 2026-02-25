"""
Tests for the Inventory Chatbot service.
"""

import json
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.chat_service import extract_sql, session_store, strip_sql_tags
from app.main import app


# ── SQL extraction tests ─────────────────────────────────────────────────

class TestExtractSQL:
    """Tests for the [SQL]...[/SQL] tag parser."""

    def test_extracts_simple_query(self):
        text = "You have 42 assets.\n\n[SQL]\nSELECT COUNT(*) FROM Assets;\n[/SQL]"
        assert extract_sql(text) == "SELECT COUNT(*) FROM Assets;"

    def test_extracts_multiline_query(self):
        text = (
            "Here is your answer.\n\n"
            "[SQL]\n"
            "SELECT s.SiteName, COUNT(*) AS AssetCount\n"
            "FROM Assets a\n"
            "JOIN Sites s ON s.SiteId = a.SiteId\n"
            "GROUP BY s.SiteName;\n"
            "[/SQL]"
        )
        sql = extract_sql(text)
        assert sql is not None
        assert "JOIN Sites" in sql
        assert "GROUP BY" in sql

    def test_returns_none_when_no_tags(self):
        text = "I cannot generate a query for that question."
        assert extract_sql(text) is None

    def test_case_insensitive_tags(self):
        text = "Answer.\n\n[sql]\nSELECT 1;\n[/sql]"
        assert extract_sql(text) == "SELECT 1;"

    def test_strips_surrounding_whitespace(self):
        text = "[SQL]\n   SELECT 1;   \n[/SQL]"
        assert extract_sql(text) == "SELECT 1;"


class TestStripSQLTags:
    """Tests for removing SQL blocks from the answer text."""

    def test_removes_sql_block(self):
        text = "You have 42 assets.\n\n[SQL]\nSELECT COUNT(*) FROM Assets;\n[/SQL]"
        result = strip_sql_tags(text)
        assert "[SQL]" not in result
        assert "SELECT" not in result
        assert "42 assets" in result

    def test_no_sql_block_unchanged(self):
        text = "No query applicable."
        assert strip_sql_tags(text) == text


# ── API endpoint tests (mocked LLM) ─────────────────────────────────────

class TestChatEndpoint:
    """Integration tests for POST /api/chat with a mocked LLM."""

    @pytest.fixture(autouse=True)
    def _clear_sessions(self):
        """Ensure a clean session store for every test."""
        session_store._sessions.clear()
        yield
        session_store._sessions.clear()

    def _mock_completion(self, content: str, prompt_tokens=50, completion_tokens=30):
        """Build a mock OpenAI completion object."""
        choice = MagicMock()
        choice.message.content = content

        usage = MagicMock()
        usage.prompt_tokens = prompt_tokens
        usage.completion_tokens = completion_tokens
        usage.total_tokens = prompt_tokens + completion_tokens

        completion = MagicMock()
        completion.choices = [choice]
        completion.usage = usage
        return completion

    @patch("app.chat_service.get_llm_client")
    def test_successful_chat(self, mock_get_client):
        llm_response = (
            "You have 150 assets in your inventory.\n\n"
            "[SQL]\n"
            "SELECT COUNT(*) AS AssetCount FROM Assets WHERE Status <> 'Disposed';\n"
            "[/SQL]"
        )
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = self._mock_completion(
            llm_response
        )
        mock_get_client.return_value = mock_client

        client = TestClient(app)
        resp = client.post(
            "/api/chat",
            json={"session_id": "test-1", "message": "How many assets do I have?"},
        )

        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert "150 assets" in body["natural_language_answer"]
        assert body["sql_query"] is not None
        assert "SELECT COUNT" in body["sql_query"]
        assert body["token_usage"]["total_tokens"] == 80
        assert body["latency_ms"] >= 0
        assert body["provider"] in ("openai", "azure")
        assert isinstance(body["model"], str)

    @patch("app.chat_service.get_llm_client")
    def test_session_memory(self, mock_get_client):
        """Two calls with the same session_id should build up history."""
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = self._mock_completion(
            "Answer 1.\n\n[SQL]\nSELECT 1;\n[/SQL]"
        )
        mock_get_client.return_value = mock_client

        client = TestClient(app)

        # First message
        client.post(
            "/api/chat",
            json={"session_id": "mem-1", "message": "First question"},
        )

        # Second message
        client.post(
            "/api/chat",
            json={"session_id": "mem-1", "message": "Follow-up question"},
        )

        # Session should now have 4 entries (2 user + 2 assistant)
        history = session_store.get("mem-1")
        assert len(history) == 4
        assert history[0]["role"] == "user"
        assert history[1]["role"] == "assistant"
        assert history[2]["role"] == "user"
        assert history[3]["role"] == "assistant"

    @patch("app.chat_service.get_llm_client")
    def test_response_without_sql(self, mock_get_client):
        """When the LLM doesn't produce SQL tags, sql_query should be null."""
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = self._mock_completion(
            "I'm sorry, I cannot answer that question with the available schema."
        )
        mock_get_client.return_value = mock_client

        client = TestClient(app)
        resp = client.post(
            "/api/chat",
            json={"session_id": "no-sql", "message": "What is the weather?"},
        )

        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["sql_query"] is None

    @patch("app.chat_service.get_llm_client")
    def test_context_forwarded(self, mock_get_client):
        """Context dict should be forwarded into the LLM messages."""
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = self._mock_completion(
            "Answer.\n\n[SQL]\nSELECT 1;\n[/SQL]"
        )
        mock_get_client.return_value = mock_client

        client = TestClient(app)
        resp = client.post(
            "/api/chat",
            json={
                "session_id": "ctx-1",
                "message": "Show me assets",
                "context": {"site": "NYC", "role": "admin"},
            },
        )

        assert resp.status_code == 200

        # Verify context was included in the messages sent to LLM
        call_args = mock_client.chat.completions.create.call_args
        messages = call_args.kwargs.get("messages") or call_args[1].get("messages")
        context_msgs = [m for m in messages if "Additional context" in m.get("content", "")]
        assert len(context_msgs) == 1
        assert "site: NYC" in context_msgs[0]["content"]

    def test_health_endpoint(self):
        client = TestClient(app)
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "healthy"}
