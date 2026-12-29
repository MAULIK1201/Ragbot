# Ragbot — Adaptive RAG Chat App

An end-to-end **Retrieval-Augmented Generation (RAG)** web application with an agentic LangGraph backend, JWT-based authentication, persistent chat history, PDF/TXT document upload, and per-request LLM provider/model selection.

The app classifies each incoming message and picks the right path: answer from **chat history**, retrieve from **uploaded documents**, use **general LLM knowledge**, or do a **web search**. The React UI stays in sync with the backend catalog of providers and models, and restores your saved conversation on refresh.

---

## Features

- **Adaptive query routing** — four routes (`history`, `index`, `general`, `search`) chosen by a classifier that also sees recent conversation context.
- **History-aware answers** — meta questions like *"what was my last question?"* are answered from stored MongoDB messages instead of fabricated from uploaded documents.
- **Document Q&A** — upload PDF or TXT files with a description; text is chunked, embedded, and indexed in FAISS for retrieval, relevance grading, and grounded generation.
- **Provider & model switching in chat** — pick Gemini, FreeLLMAPI, or OpenRouter and a specific model per request; the backend validates choices and applies them request-scoped without restarting the server.
- **Persistent chat sessions** — messages are saved in MongoDB and reloaded on page refresh, with a loading indicator while workspace data is fetched.
- **Authentication** — signup/login with Argon2 password hashing and JWT tokens via a dedicated auth service.
- **OpenAI-compatible model listing** — `GET /v1/models` and `GET /rag/providers` expose the active catalog.

---

## Architecture

```
┌──────────────────────────┐        ┌──────────────────────────┐
│  React + Vite frontend   │───────▶│  RAG API  (port 8000)    │
│  • Chat & document view  │        │  • POST /rag/query       │
│  • Provider/model picker │        │  • POST /rag/documents/… │
│  • Auth screens          │──┐     │  • GET /rag/providers    │
└──────────────────────────┘  │     │  • GET /rag/history/…    │
                              │     │  • GET /v1/models        │
                              │     └────────────┬─────────────┘
                              │                  │
                              │                  ▼
                              │     ┌──────────────────────────┐
                              │     │  LangGraph workflow      │
                              │     │  query_analysis → route  │
                              │     │  ├─ history_llm          │
                              │     │  ├─ retriever → grade →  │
                              │     │  │   rewrite / generate   │
                              │     │  ├─ general_llm          │
                              │     │  └─ web_search → generate│
                              │     └───┬──────────┬───────────┘
                              │         │          │
                              │     FAISS index   LLM providers
                              │     (in-memory)   (LiteLLM / ADK)
                              │
                              ▼
                   ┌──────────────────────────┐
                   │ Auth API  (port 8082)    │
                   │ • /api/init              │
                   │ • /api/create_user       │
                   │ • /api/login             │
                   └────────────┬─────────────┘
                                ▼
                        MongoDB (chat_history, users)
```

**Request flow:** `POST /rag/query` validates `provider`/`model`, loads the session's messages from MongoDB, runs the LangGraph graph with a request-scoped chat model, then saves the assistant reply back to MongoDB.

---

## Project structure

```
.
├── Adaptive-Rag-main/          # Python FastAPI backend
│   ├── src/
│   │   ├── main.py             # RAG FastAPI app (port 8000)
│   │   ├── auth_service.py     # Auth FastAPI app (port 8082)
│   │   ├── api/                # RAG and auth routes
│   │   ├── rag/                # LangGraph builder, ADK retriever, upload, index
│   │   ├── llms/               # LiteLLM model factory
│   │   ├── memory/             # MongoDB chat history
│   │   ├── models/             # Pydantic request/state models
│   │   ├── config/             # Prompts (YAML) and settings
│   │   ├── core/               # Config and logging
│   │   └── tools/              # Routing and grading tools
│   ├── tests/                  # unittest suite
│   ├── requirements.txt
│   └── .env.example
├── frontend/                   # React + Vite UI
│   └── src/App.jsx             # Auth, chat, uploads, provider/model pickers
└── starting_command.txt        # Quick reference for the 3 startup commands
```

---

## Quick start

### Prerequisites

- Python 3.11+ (virtual environment with `requirements.txt`)
- Node.js 18+ and npm
- MongoDB running locally (default `mongodb://localhost:27017`)
- API keys for at least one LLM provider (see `.env.example`)

### 1. Configure the backend

```powershell
cd "Adaptive-Rag-main"
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env   # then fill in your API keys
```

Key environment variables:

| Variable | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Google Gemini API key (default provider) |
| `FREELLMAPI_KEY`, `FREELLMAPI_BASE_URL` | FreeLLMAPI credentials |
| `OPENROUTER_API_KEY` | OpenRouter credentials |
| `TAVILY_API_KEY` | Web search (`search` route) |
| `MONGODB_URL`, `MONGODB_DB_NAME` | MongoDB connection and database |
| `AUTH_JWT_SECRET` | Stable JWT signing secret (set in production) |

### 2. Start the three services

**Terminal 1 — RAG backend (port 8000)**
```powershell
cd "Adaptive-Rag-main"
.\venv\Scripts\activate
python -m uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2 — Auth backend (port 8082)**
```powershell
cd "Adaptive-Rag-main"
.\venv\Scripts\activate
python -m uvicorn src.auth_service:app --reload --host 127.0.0.1 --port 8082
```

**Terminal 3 — React frontend**
```powershell
cd "frontend"
npm install
npm run dev
```

The frontend defaults to `http://<current-host>:8000` for RAG and `http://<current-host>:8082/api` for auth. Override with `VITE_RAG_API_URL` and `VITE_AUTH_API_URL` if needed.

---

## API overview

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Backend health check |
| `GET` | `/rag/providers` | Provider/model catalog used by the UI |
| `GET` | `/v1/models` | OpenAI-compatible model list |
| `GET` | `/rag/history/{session_id}` | Saved messages for a chat session |
| `POST` | `/rag/query` | Run a query with `query`, `session_id`, optional `provider` and `model` |
| `POST` | `/rag/documents/upload` | Upload `file` (PDF/TXT) with a `description` form field or `X-Description` header |
| `POST` | `/api/init`, `/api/create_user`, `/api/login` | Authentication endpoints on port 8082 |

Example query:

```bash
curl -X POST http://localhost:8000/rag/query \
  -H "Content-Type: application/json" \
  -d '{"query":"Summarize the uploaded report","session_id":"user:demo","provider":"gemini","model":"gemini-3.5-flash-lite"}'
```

Available providers and models are defined in `Adaptive-Rag-main/src/api/routes.py` (`PROVIDER_MODELS`). The frontend fetches this catalog on load, so adding a model on the backend makes it appear in the UI automatically.

---

## Tests

```powershell
cd "Adaptive-Rag-main"
.\venv\Scripts\python.exe -m unittest discover -s tests
```

Frontend production build check:

```powershell
cd "frontend"
npm run build
```

---

## Notes & limitations

- The FAISS document index is **in-memory**: uploading a new document replaces the current index, and indexed documents are lost when the RAG backend restarts. Chat history in MongoDB is unaffected.
- Set `AUTH_JWT_SECRET` to a fixed value; otherwise a temporary secret is generated and existing JWTs become invalid when the auth service restarts.
- Prompts for classification, grading, generation, history answers, and the retrieval agent live in `Adaptive-Rag-main/src/config/prompts.yaml`.
