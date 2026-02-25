"""
FastAPI application – entry point for the Inventory Chatbot service.
"""

from fastapi import FastAPI, HTTPException

from app.chat_service import chat
from app.config import settings
from app.models import ChatRequest, ChatResponse

app = FastAPI(
    title="Inventory Chatbot API",
    description=(
        "AI chat service that answers inventory and business questions "
        "and returns the corresponding SQL query."
    ),
    version="1.0.0",
)


@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest) -> ChatResponse:
    """
    Accept a user message, generate a natural-language answer and the
    corresponding SQL query using an LLM.
    """
    response = chat(
        session_id=request.session_id,
        message=request.message,
        context=request.context,
        settings=settings,
    )

    if response.status == "error":
        raise HTTPException(status_code=502, detail=response.error_message)

    return response


@app.get("/health")
async def health() -> dict:
    """Simple health-check endpoint."""
    return {"status": "healthy"}
