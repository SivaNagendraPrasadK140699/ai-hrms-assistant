# AI-Powered HRMS Assistant

A conversational assistant for HRMS: answers HR-policy questions (RAG) and
performs HRMS operations (AI agent + MCP tools).

**Current status: Phase 3: RAG. HR/admins upload policy PDFs, and the assistant answers from them with page citations.**

## HR policy documents (RAG)

1. Log in as an `hr` or `admin` user and open **📄 HR Documents** in the sidebar.
2. Upload a PDF. Try the fictional sample: `documents/hr-policies/sample_hr_policy.pdf`.
3. Ask policy questions in the chat. Answers cite sources such as `[1] Nimbus HR Policy, p. 2`.
   Click a source to open the PDF at that page.

Pipeline: PDF → text per page (pypdf) → overlapping chunks → embeddings
(`all-minilm` via Ollama = all-MiniLM-L6-v2) → FAISS index (`backend/data/faiss.index`),
with the chunk text stored in PostgreSQL. Tune it with `CHUNK_SIZE`, `CHUNK_OVERLAP`, `RAG_TOP_K` and `RAG_MIN_SCORE`.

```bash
ollama pull all-minilm                      # embedding model (45 MB)
python -m app.scripts.rebuild_index         # re-embed all chunks (after changing EMBEDDING_MODEL)
```

## LLM setup

The backend uses the official `openai` SDK against any OpenAI-compatible API,
configured in `backend/.env` (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`).

Local and free with [Ollama](https://ollama.com):

```bash
ollama list                       # installed models
ollama pull phi3                  # if missing
cd backend && python -m app.scripts.check_llm   # smoke test
```

Local models need free RAM (about 3.5 GB for phi3, 5.5 GB or more for mistral).
To use OpenAI instead, change the three `LLM_*` values. No code changes are needed.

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
# Put a real secret in JWT_SECRET_KEY (in .env), generated with:
python3 -c "import secrets; print(secrets.token_urlsafe(64))"

alembic upgrade head          # create/upgrade database tables
# Create the first admin (admins/HR cannot self-register):
python -m app.scripts.create_user --email admin@example.com --name "Admin User" --role admin
uvicorn app.main:app --reload
```

Employees create their own accounts on the **Register** page (always with
role `employee`). Control this with `ALLOW_REGISTRATION` and
`ALLOWED_EMAIL_DOMAINS` in `backend/.env`.

Always run backend commands from the `backend/` folder.

### Database migrations (Alembic)

| Command | Purpose |
|---|---|
| `alembic upgrade head` | Apply all pending migrations |
| `alembic current` | Show the database's current version |
| `alembic history` | List all migrations |
| `alembic check` | Verify models and database match |
| `alembic revision --autogenerate -m "msg"` | Draft a new migration after changing models (always review it) |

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

## API

🔒 = requires header `Authorization: Bearer <access_token>`

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | API + database status |
| POST | `/api/auth/register` | `{full_name, email, password}` → creates an employee, returns token |
| POST | `/api/auth/login` | `{email, password}` → `{access_token, expires_in, user}` |
| GET | `/api/auth/me` 🔒 | Current user |
| POST | `/api/chat` 🔒 | Send `{message, conversation_id?}`; returns both messages |
| GET | `/api/conversations` 🔒 | Your conversations (most recent first) |
| GET | `/api/conversations/{id}` 🔒 | One of your conversations with messages |

| POST | `/api/documents` 🔒 HR/admin | Upload a PDF (multipart: `file`, optional `title`) |
| GET | `/api/documents` 🔒 HR/admin | List documents |
| GET | `/api/documents/{id}/file` 🔒 | Download/view the PDF (any logged-in user) |
| DELETE | `/api/documents/{id}` 🔒 HR/admin | Delete a document, its chunks and vectors |

In Swagger (`/docs`): call `/api/auth/login`, copy `access_token`, click **Authorize**, paste it.
