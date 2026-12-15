# Enterprise AI Hiring Platform — Master Blueprint & AI IDE Guide

> **Purpose of this file:** Open this repository (`d:\RAG`) in your IDE and reference this file (`PROJECT_BLUEPRINT.md`) so any engineer or AI coding assistant follows our exact architecture, fresher-friendly teaching style, and 20-step incremental build workflow.

---

## 1. Project Identity & Mentor Rules
- **Product:** Enterprise Multi-Tenant AI Hiring Platform (ATS + AI Resume Screening + RAG + Adaptive AI Interview + Isolated Coding Assessment + Explainable HR Reporting).
- **Target Learner Level:** Fresher transitioning into AI Engineering (knows Python/JS/React/SQL/REST/Git basics; learning Advanced Python, TypeScript, FastAPI, PostgreSQL, pgvector, LangChain, LangGraph, RAG, AI Agents, MCP, Docker, AWS).
- **Teaching Style:**
  1. Never dump the entire app at once or blindly generate code.
  2. Explain every new technology using the **14-point framework** (What, Why, Problem Solved, Internals, Components, Types, Company Usage, Project Usage, Architecture, Example, Line-by-Line Code, Use Cases, Common Mistakes, Interview Q&A).
  3. Use simple English (and Telugu + English / Tinglish analogies when helpful) plus Mermaid diagrams.
  4. Never skip fundamentals, security, or tests.

---

## 2. Core Architectural Decisions (Senior Review)
1. **Modular Monolith Backend (FastAPI):** Start with one clean FastAPI codebase (`apps/api/app/modules/<domain>/`) separated into `router.py -> service.py -> repository.py -> models.py` + `schemas.py`, instead of premature microservices.
2. **Strict Multi-Tenancy:** Every tenant-owned table, file path, and vector chunk includes `company_id`, derived strictly from the authenticated user context—never trusted from raw client input.
3. **Database + Vector Store (`PostgreSQL + pgvector`):** Store relational records and RAG embeddings in the same ACID database for simple joins and strict `company_id` filtering.
4. **Provider-Agnostic LLM Gateway (`BaseLLMProvider`):** Wrap Gemini behind a Python `Protocol` interface so Claude, OpenAI, or `MockLLMProvider` (offline tests) can swap in without rewriting business modules.
5. **Agents vs Workflows vs Deterministic Services:**
   - **Stateful Agents (LangGraph):** Interview Conversation Agent, Coding Evaluation Agent.
   - **Structured LLM Pipelines:** Resume Screening, Interview Planning, Question Generation, Transcript Communication Analysis, Report Generation, Analytics.
   - **Deterministic Services (No LLM):** Speech-to-Text (Whisper), Text-to-Speech, Scheduling, Email Notifications.
6. **Text Interview Before Voice/WebRTC:** Perfect the LangGraph interviewer brain in text first, then layer WebSockets + STT/TTS + WebRTC/LiveKit.
7. **Isolated Code Execution:** Untrusted candidate code (Python, Java, JS, TS, C++, C#, Go, Rust) must **never** execute on the FastAPI server—always use **Judge0** / isolated containers with no internet and strict CPU/RAM/time caps.
8. **Ethical & Explainable AI Hiring:** Never evaluate facial expressions, gaze, or vocal tone. Every AI score must cite resume/transcript evidence and allow HR human review & override.

---

## 3. Enterprise System Architecture

```mermaid
flowchart TD
    subgraph Clients["Client Layer"]
        WebUI["Next.js Web App (HR, Admin, Candidate)"]
        LiveClient["Interview Room UI (WebSocket / WebRTC + Monaco Editor)"]
    end

    subgraph Edge["Edge & Security (Phase 16+)"]
        Nginx["NGINX Reverse Proxy (TLS, Rate Limiting)"]
    end

    subgraph CoreBackend["Modular Monolith Backend (FastAPI)"]
        Auth["Auth & Tenant Guard (JWT / RBAC)"]
        ATS["ATS Module (Companies, Jobs, Candidates)"]
        InterviewAPI["Interview Orchestrator (WebSockets + LangGraph)"]
        EvalAPI["Assessment & Evaluation API"]
        LLMAdapter["LLM Gateway Adapter (Gemini / OpenAI / Claude)"]
    end

    subgraph AsyncLayer["Async Processing & Real-Time"]
        Redis[("Redis (Queue, Cache, Pub/Sub)")]
        Worker["Background Workers (Resume Parsing, RAG Indexing, Reports)"]
        Speech["Speech Layer (STT Whisper / TTS)"]
    end

    subgraph Sandbox["Isolated Code Execution"]
        Judge0["Judge0 Execution Cluster (Docker Isolated, No Internet)"]
    end

    subgraph Data["Persistence & Storage"]
        PG[("PostgreSQL + pgvector (Multi-Tenant Data + Embeddings)")]
        S3[("AWS S3 / Local Storage (Resumes, Audio, Artifacts)")]
    end

    WebUI --> Nginx
    LiveClient --> Nginx
    Nginx --> Auth
    Auth --> ATS
    Auth --> InterviewAPI
    Auth --> EvalAPI

    ATS --> PG
    ATS --> S3
    ATS --> Redis

    Redis --> Worker
    Worker --> S3
    Worker --> PG
    Worker --> LLMAdapter

    InterviewAPI --> Speech
    InterviewAPI --> LLMAdapter
    InterviewAPI --> PG
    InterviewAPI --> Redis

    EvalAPI --> Judge0
    EvalAPI --> LLMAdapter
    EvalAPI --> PG
```

---

## 4. Database ER Architecture (Multi-Tenant + Vector)

```mermaid
erDiagram
    COMPANIES ||--o{ USERS : employs
    COMPANIES ||--o{ JOBS : posts
    COMPANIES ||--o{ CANDIDATES : tracks
    COMPANIES ||--o{ AUDIT_LOGS : records
    COMPANIES ||--o{ SUBSCRIPTIONS : has

    JOBS ||--o{ APPLICATIONS : receives
    CANDIDATES ||--o{ APPLICATIONS : submits
    CANDIDATES ||--o{ RESUMES : uploads

    RESUMES ||--o{ DOCUMENT_CHUNKS : splits_into
    JOBS ||--o{ DOCUMENT_CHUNKS : splits_into

    APPLICATIONS ||--o{ SCREENING_RESULTS : evaluated_by
    APPLICATIONS ||--o{ INTERVIEWS : schedules

    INTERVIEWS ||--o{ INTERVIEW_TURNS : contains
    INTERVIEWS ||--o{ CODING_SUBMISSIONS : includes
    INTERVIEWS ||--o{ INTERVIEW_REPORTS : produces
```

---

## 5. Folder Structure Target

```text
ai-hiring-platform/
├── .github/workflows/          # CI/CD (Phase 16)
├── docs/                       # BRD, SRS, TDD, Diagrams, Test Reports per module
├── infra/                      # Docker, NGINX, Prometheus, Grafana (Phase 16-18)
├── apps/
│   ├── web/                    # Next.js + TypeScript + Tailwind + Shadcn UI
│   └── api/                    # FastAPI Modular Monolith
│       ├── app/
│       │   ├── core/           # config.py, logging.py, security.py, db.py
│       │   ├── ai/             # base.py (Protocol), adapters, prompts, rag, langgraph, mcp
│       │   ├── modules/        # auth, companies, jobs, candidates, interviews, assessments, reports
│       │   ├── workers/        # Redis background workers
│       │   └── main.py
│       ├── alembic/
│       ├── tests/              # unit/, integration/, security/
│       └── pyproject.toml
├── .env.example
├── .gitignore
├── PROJECT_BLUEPRINT.md
└── README.md
```

---

## 6. Technology Learning Roadmap
- **Learn NOW (Phases 1–3):** Advanced Python (type hints, `async`/`await`, `Protocol`, Pydantic), TypeScript basics, FastAPI, Next.js App Router, Tailwind CSS, `.env` hygiene, Git workflow.
- **Learn DURING Development (Phases 4–14):** PostgreSQL, async SQLAlchemy, Alembic, Clerk/Auth.js + JWT + RBAC, PyMuPDF/`pdfplumber`, Gemini Structured Outputs & Tool Calling, `pgvector` & RAG, LangGraph, MCP, WebSockets, Whisper/TTS/LiveKit, Monaco + Judge0, Redis workers.
- **Learn LATER (Phases 15–18):** Pytest integration/security testing, Playwright E2E, Docker & Compose, GitHub Actions, NGINX, AWS (S3, RDS, ECS/EC2), Prometheus & Grafana.

---

## 7. Mandatory 20-Step Sequence Per Module
For every module/phase, follow Steps 1–20 in order and wait for learner validation before advancing:
1. Business Requirements
2. Functional Requirements
3. Non-Functional Requirements
4. User Stories
5. Acceptance Criteria
6. Technology Selection & Justification
7. Database Design
8. ER Diagram
9. Architecture Diagram
10. Folder Structure
11. API Design
12. Backend Development
13. Frontend Development
14. AI Integration (if applicable)
15. Unit Testing
16. Integration Testing
17. Security Testing
18. Documentation
19. Code Review
20. Module Completion Checklist

---

## 8. Current Project Status
- **Completed:** Root initialization (`README.md`, `.gitignore`, `.env.example`), Module 1 doc (`docs/modules/01-foundation.md`), Phase 1 Steps 1–11 (Design & Concepts).
- **Next Action:** Phase 1 Steps 12–20 — Create Python `.venv`, `apps/api/pyproject.toml`, `config.py`, `logging.py`, `base.py` (`BaseLLMProvider`), `mock_provider.py`, and passing `pytest` unit tests.
