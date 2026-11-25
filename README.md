# AI-Powered HRMS Assistant

A conversational assistant for HRMS: answers HR-policy questions (RAG) and
performs HRMS operations (AI agent + MCP tools).

**Current status: Phase 1: basic chat application (placeholder replies, no AI yet).**

## Architecture (target)

```
React ──HTTP/JSON──► FastAPI ──► ChatService ──► LangGraph Agent
                       │                          ├─► RAG (FAISS + Postgres chunks) ─► LLM
                       ▼                          └─► MCP client ──► MCP Server ──► HRMS APIs
                   PostgreSQL
```

| Folder | Purpose |
|---|---|
| `frontend/` | React (Vite) chat UI |
| `backend/` | FastAPI app: API routes, services, DB models |
| `mcp-server/` | (Phase 4) independent MCP server exposing HRMS tools |
| `documents/` | (Phase 3) HR policy PDFs |

## Prerequisites

- Python 3.10+
- Node.js 20+
- Docker (for PostgreSQL)

## Setup and run

### 1. Database

```bash
cp .env.example .env          # edit the password if you like
docker compose up -d
docker compose ps             # STATUS should show "healthy"
```

PostgreSQL is exposed on **localhost:5433** (5432 is often taken by a local install).

### 2. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # DATABASE_URL must match the root .env values
uvicorn app.main:app --reload
```

- API: http://localhost:8000
- Swagger docs: http://localhost:8000/docs
- Health: http://localhost:8000/api/health

### 3. Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open http://localhost:5173

## Tests

```bash
cd backend
source .venv/bin/activate
pytest -v
```

Tests use a temporary SQLite database and do not touch PostgreSQL.

## API (Phase 1)

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | API + database status |
| POST | `/api/chat` | Send `{message, conversation_id?}`; returns both messages |
| GET | `/api/conversations` | List conversations (most recent first) |
| GET | `/api/conversations/{id}` | One conversation with messages |
