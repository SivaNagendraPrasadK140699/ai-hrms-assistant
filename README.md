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

### 4. Mock HRMS API (Phase 4)

A separate service that stands in for a company's real HRMS. It owns the
fictional employee, onboarding and leave data in its own database (`hrms_core`),
and the MCP server calls it. Every route except `/health` needs the header
`X-API-Key`.

```bash
docker exec hrms-postgres createdb -U hrms hrms_core   # once
cd hrms-api
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # then set HRMS_API_KEY (see the comment in the file)
python -m app.scripts.seed      # tables + 6 fictional employees (--reset to start over)
uvicorn app.main:app --reload --port 8001
```

Swagger: http://localhost:8001/docs (click **Authorize** and paste the API key).

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Status (no key needed) |
| GET | `/employees?q=&department=&status=&limit=` | Search by name, email or code |
| POST | `/employees` | Create; the code (EMP0007) is generated |
| GET | `/employees/{code}` | One employee |
| PATCH | `/employees/{code}` | Partial update (only the fields sent) |
| POST | `/employees/{code}/onboarding` | Start onboarding (creates the 7-task checklist) |
| GET | `/employees/{code}/onboarding` | Onboarding status and tasks |
| PATCH | `/employees/{code}/onboarding/tasks/{id}` | `{status: completed \| pending}` |
| GET | `/employees/{code}/leave?year=` | Leave balances (default: this year) |

### 5. MCP server (Phase 4)

Exposes HRMS operations as MCP tools for the AI agent. It holds no data: every
tool calls the HRMS API above (which must be running).

```bash
cd mcp-server
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # set HRMS_API_KEY = the same key as in hrms-api/.env
python -m app.server            # MCP endpoint: http://127.0.0.1:8100/mcp
```

- Health (includes whether the HRMS is reachable): http://127.0.0.1:8100/health
- Try the tools by hand with the MCP Inspector: `npx @modelcontextprotocol/inspector`,
  then choose transport **Streamable HTTP** and URL `http://127.0.0.1:8100/mcp`.

| Tool | Kind | Calls |
|---|---|---|
| `search_employees` | read | `GET /employees` (compact summary) |
| `get_employee` | read | `GET /employees/{code}` |
| `create_employee` | write | `POST /employees` |
| `update_employee` | write | `PATCH /employees/{code}` |
| `start_onboarding` | write | `POST /employees/{code}/onboarding` |
| `get_onboarding_status` | read | `GET /employees/{code}/onboarding` |
| `get_employee_leave` | read | `GET /employees/{code}/leave` |

## Tests

```bash
cd backend && source .venv/bin/activate && pytest -v
cd hrms-api && source .venv/bin/activate && pytest -v
cd mcp-server && source .venv/bin/activate && pytest -v   # no running services needed
```

Tests use temporary SQLite databases and do not touch PostgreSQL.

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
