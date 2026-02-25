# Inventory Chatbot with "Present Query" Output

An AI-powered chat service that answers inventory and business questions. For each answer it returns:

- A **natural-language answer** explaining the result
- The **exact SQL query** the system would run against the database

> **Note:** This service does not connect to a live database. It uses an LLM with the full database schema embedded in context to generate accurate SQL Server queries.

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Installation](#installation)
3. [Configuration](#configuration)
4. [Running the Server](#running-the-server)
5. [API Reference](#api-reference)
6. [Usage Examples](#usage-examples)
7. [Running Tests](#running-tests)
8. [Project Structure](#project-structure)

---

## Architecture

![Architecture Diagram](diagrams/architecture.png)

---

## Prerequisites

- **Python 3.10+**
- An LLM provider — one of:
  - **Local LLM** via [LM Studio](https://lmstudio.ai/) or [Ollama](https://ollama.ai/) (recommended for testing — free, no API key needed)
  - **OpenAI** API key ([platform.openai.com](https://platform.openai.com/))
  - **Azure OpenAI** resource
  - **Google Gemini** API key ([aistudio.google.com](https://aistudio.google.com/apikey))

---

## Installation

```bash
# Clone the repository
git clone <repo-url>
cd inventory_chat_assignment

# (Optional) Activate your conda environment
conda activate langchain

# Install dependencies
pip install -r requirements.txt
```

---

## Configuration

Copy the example environment file and edit it:

```bash
cp .env.example .env
```

### Provider Options

Edit `.env` to match your provider:

#### Local LLM (LM Studio / Ollama)

```env
PROVIDER=local
MODEL_API_KEY=not-needed
MODEL_NAME=google/gemma-3-4b
LOCAL_BASE_URL=http://localhost:1234/v1
```

> Start your local LLM server first (e.g. load a model in LM Studio), then start this service.

#### OpenAI

```env
PROVIDER=openai
MODEL_API_KEY=sk-your-key-here
MODEL_NAME=gpt-4o-mini
```

#### Azure OpenAI

```env
PROVIDER=azure
MODEL_API_KEY=your-azure-key
MODEL_NAME=your-deployment-name
AZURE_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_API_VERSION=2024-02-15-preview
```

#### Google Gemini

```env
PROVIDER=gemini
MODEL_API_KEY=your-gemini-key
MODEL_NAME=gemini-2.0-flash
```

---

## Running the Server

```bash
uvicorn app.main:app --reload
```

The API will be available at **http://localhost:8000**.

- Swagger UI docs: http://localhost:8000/docs
- Health check: http://localhost:8000/health

---

## API Reference

### `POST /api/chat`

Send a natural-language question about your inventory data.

**Request Body:**

| Field        | Type   | Required | Description                                               |
| ------------ | ------ | -------- | --------------------------------------------------------- |
| `session_id` | string | Yes      | Identifies the conversation (enables follow-up questions) |
| `message`    | string | Yes      | Your question                                             |
| `context`    | object | No       | Optional key-value pairs for additional context           |

**Response Body:**

| Field                     | Type           | Description                                          |
| ------------------------- | -------------- | ---------------------------------------------------- |
| `natural_language_answer` | string         | Human-readable answer                                |
| `sql_query`               | string \| null | The SQL Server query that would answer the question  |
| `token_usage`             | object         | `{ prompt_tokens, completion_tokens, total_tokens }` |
| `latency_ms`              | integer        | Response time in milliseconds                        |
| `provider`                | string         | Which LLM provider was used                          |
| `model`                   | string         | Which model was used                                 |
| `status`                  | string         | `"ok"` or `"error"`                                  |

### `GET /health`

Returns `{"status": "healthy"}`.

---

## Usage Examples

### Basic question

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "s1",
    "message": "How many assets do I have?"
  }'
```

**Response:**

```json
{
  "natural_language_answer": "To determine the total number of assets, you would run the following query...",
  "sql_query": "SELECT COUNT(*) AS AssetCount FROM Assets WHERE Status <> 'Disposed';",
  "token_usage": {
    "prompt_tokens": 2214,
    "completion_tokens": 45,
    "total_tokens": 2259
  },
  "latency_ms": 12272,
  "provider": "local",
  "model": "google/gemma-3-4b",
  "status": "ok"
}
```

### Follow-up question (same session_id)

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "s1",
    "message": "Break that down by site"
  }'
```

The service remembers the previous question and generates a grouped-by-site query.

### More example prompts

| Prompt                               | What it generates                               |
| ------------------------------------ | ----------------------------------------------- |
| `"How many assets by site?"`         | `GROUP BY` query joining Assets and Sites       |
| `"Total value of assets per site"`   | `SUM(Cost)` grouped by SiteName                 |
| `"Assets purchased this year"`       | Filters by `PurchaseDate`                       |
| `"Top vendor report"`                | Vendor ranking by asset count or PO value       |
| `"Quarterly billing totals"`         | `DATEPART` aggregation on Bills                 |
| `"Open purchase orders"`             | Filters PurchaseOrders by `Status = 'Open'`     |
| `"Asset category breakdown"`         | `GROUP BY Category`                             |
| `"Customer sales orders last month"` | Joins SalesOrders with Customers, date-filtered |

### With context

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "s2",
    "message": "Show me all assets",
    "context": { "site": "New York", "role": "admin" }
  }'
```

Context is passed to the LLM as additional information to scope the query.

### Quick test (PowerShell one-liner)

> **Tip:** Multiline `curl` commands don't work in PowerShell. Use this instead:

```powershell
python -c "import httpx, json; r = httpx.post('http://127.0.0.1:8000/api/chat', json={'session_id':'test1','message':'How many assets by site?'}, timeout=300.0); print(json.dumps(r.json(), indent=2))"
```

### Using Python

```python
import httpx

response = httpx.post(
    "http://localhost:8000/api/chat",
    json={
        "session_id": "py-session",
        "message": "What are the open purchase orders?",
    },
    timeout=120.0,
)

data = response.json()
print(data["natural_language_answer"])
print(data["sql_query"])
```

---

## Running Tests

```bash
pytest tests/ -v
```

Tests use a mocked LLM client — **no API key or running server required**.

---

## Project Structure

```
inventory_chat_assignment/
├── app/
│   ├── __init__.py
│   ├── config.py           # Environment config (provider, keys, URLs)
│   ├── schema.py            # SQL DDL embedded + system prompt builder
│   ├── providers.py         # LLM client factory (OpenAI / Azure / Gemini / Local)
│   ├── models.py            # Pydantic request/response models
│   ├── chat_service.py      # Core: session memory, LLM call, SQL extraction
│   └── main.py              # FastAPI app with POST /api/chat
├── schema/
│   └── init.sql             # Reference SQL Server DDL
├── tests/
│   └── test_chat.py         # Unit + integration tests (12 tests)
├── .env                     # Your local config (gitignored)
├── .env.example             # Template config
├── requirements.txt         # Python dependencies
└── README.md                # This file
```
