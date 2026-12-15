# Architecture, Deployment & Operations Runbook

## 1. Implemented System Modules (`apps/api/app/`)
- **Core (`core/`):** Typed `Settings` (`config.py`), async SQLAlchemy + dual-mode `EmbeddingVector` (`pgvector` on Postgres, JSON cosine fallback on SQLite), PBKDF2 + HS256 JWT + RBAC (`security.py`), structured JSON logs (`logging.py`), Prometheus metrics (`metrics.py`), local/S3 storage with `%PDF-` magic-byte checks (`storage.py`).
- **AI Layer (`ai/`):**
  - `base.py` + `factory.py` + `adapters/{mock_provider,gemini_provider}.py` (`BaseLLMProvider` Protocol)
  - `rag/`: multi-engine PDF extraction (`PyMuPDF` -> `pdfplumber` -> `pypdf`), section-aware chunking, `TenantVectorStore` strictly scoped by `company_id`, RAG retrieval evaluation
  - `pipelines/hiring_pipelines.py`: prompt-versioned structured pipelines (resume parser, RAG screening, interview planner, transcript communication analyzer, coding reviewer, final report generator)
  - `langgraph/`: stateful `build_interview_graph` (no-repeat memory + shallow-answer follow-up probing) and `build_coding_eval_graph`
  - `mcp/server.py`: FastMCP/MCPServer exposing tenant-scoped tools (`search_candidate_chunks`, `get_job_rubric`, `list_question_bank`, `get_interview_transcript`)
- **Domain Modules (`modules/`):** `auth`, `companies`, `jobs`, `candidates`, `applications`, `interviews` (HTTP + WebSockets + STT/TTS + `.ics` + LiveKit tokens), `assessments` (8-language Judge0 adapter + non-executing offline static AST validation), `reports` (explainable scorecards + HR human override + analytics), `notifications` + `workers/queue.py`.

## 2. Running Locally
### Backend (`apps/api`)
```powershell
cd d:\RAG\apps\api
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
### Frontend (`apps/web`)
```powershell
cd d:\RAG\apps\web
npm run dev
```
### Full Stack via Docker Compose
```powershell
cd d:\RAG\infra
docker compose up --build
```
- Web UI: `http://localhost:3000` (or `http://localhost` via NGINX)
- FastAPI Docs: `http://localhost:8000/docs`
- Prometheus Metrics: `http://localhost:8000/metrics` (scraped at `http://localhost:9090`)

## 3. Verification Commands
- Backend tests: `cd d:\RAG\apps\api && .\.venv\Scripts\pytest.exe -v`
- Backend lint: `cd d:\RAG\apps\api && .\.venv\Scripts\ruff.exe check --ignore E501 app tests`
- Frontend typecheck & build: `cd d:\RAG\apps\web && npm run typecheck && npm run build`
