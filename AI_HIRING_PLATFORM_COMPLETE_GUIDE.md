# Enterprise AI Hiring Platform — Complete Architecture, Roadmap & AI Engineering Guide

> **How to use this document:**
> - **For You (The Developer / Learner):** Your complete end-to-end textbook, architecture reference, and 18-phase build plan.
> - **For Your IDE / AI Assistant:** Open `d:\RAG` in VS Code / Cursor / Antigravity and reference `@AI_HIRING_PLATFORM_COMPLETE_GUIDE.md` so every module follows the exact architecture, security rules, 14-point teaching style, and 20-step build sequence.

---

## Table of Contents
1. [Product Vision, User Roles & Core Modules](#1-product-vision-user-roles--core-modules)
2. [Senior Architect Critical Review](#2-senior-architect-critical-review)
3. [Enterprise System Architecture](#3-enterprise-system-architecture)
4. [Complete Technology Stack & Justification](#4-complete-technology-stack--justification)
5. [Fresher Learning Roadmap (Now vs During vs Later)](#5-fresher-learning-roadmap-now-vs-during-vs-later)
6. [10-Module System Breakdown](#6-10-module-system-breakdown)
7. [AI Engineering & Multi-Agent Architecture](#7-ai-engineering--multi-agent-architecture)
8. [Complete 12-Step RAG Architecture](#8-complete-12-step-rag-architecture)
9. [Real-Time AI Interview System Architecture](#9-real-time-ai-interview-system-architecture)
10. [Isolated Coding Assessment Architecture](#10-isolated-coding-assessment-architecture)
11. [Database & Multi-Tenant Architecture](#11-database--multi-tenant-architecture)
12. [Security, Privacy & Ethical AI Guardrails](#12-security-privacy--ethical-ai-guardrails)
13. [DevOps, AWS Deployment & Monitoring](#13-devops-aws-deployment--monitoring)
14. [Complete 18-Phase Development Roadmap](#14-complete-18-phase-development-roadmap)
15. [Project Folder Structure](#15-project-folder-structure)
16. [Mandatory 14-Point Teaching & 20-Step Module Rules](#16-mandatory-14-point-teaching--20-step-module-rules)
17. [IDE Onboarding Prompt & Current Status](#17-ide-onboarding-prompt--current-status)

---

## 1. Product Vision, User Roles & Core Modules

### Product Name
**Enterprise AI Hiring Platform** — A multi-tenant **ATS + AI Resume Screening + Adaptive AI Interview + Isolated Coding Assessment + Explainable HR Dashboard** SaaS platform that automates first-round recruitment with human-in-the-loop oversight.

### User Roles
1. **Job Seeker (Candidate):** Uploads resume, applies to jobs, completes scheduled AI text/voice/video interviews and coding assessments, views application status.
2. **HR / Recruiter:** Creates jobs, reviews AI-screened candidates with evidence quotes, schedules/reviews AI interviews, overrides AI scores, adds interview notes.
3. **Company Administrator:** Manages company profile, invites recruiters, configures hiring rubrics, views company-wide analytics, manages subscription & billing.
4. **Platform Administrator:** Manages all tenant companies, platform health, global quotas, abuse monitoring, and compliance audits.

### 22 Product Capabilities
Authentication & Authorization • Company Management • Candidate Management • Job Management • Resume Upload • Resume Parsing • AI Resume Screening • Job Matching • Interview Scheduling • AI Interview • Question Generation • Live Audio/Video Interview • Coding Assessment • AI Evaluation • Interview Reports • HR Dashboard • Candidate Dashboard • Email Notifications • Analytics • Subscription Management • Audit Logs • Strict Multi-Tenant Data Isolation.

---

## 2. Senior Architect Critical Review

### A. Unnecessary or Premature Technologies (Defer Until Needed)
- **12 Autonomous AI Agents on Day 1:** Scheduling, email notifications, STT, and TTS are deterministic services—not agents. Resume screening and report generation are structured LLM workflows. Only **Interview Conversation** and **Coding Evaluation** truly need stateful agent loops.
- **LangChain Abstraction on Day 1:** Learn raw Gemini API calls + Pydantic structured outputs first so you understand prompts, tokens, and JSON schemas before introducing **LangGraph** in Phases 8–9.
- **Self-Hosted Whisper & Raw WebRTC on Day 1:** Self-hosting Whisper needs GPUs, and raw WebRTC requires STUN/TURN infrastructure. Build and test the **Text Interview** first, then layer cloud STT/TTS and LiveKit/WebRTC.
- **Microservices, NGINX, Prometheus, Grafana on Day 1:** Start with a **Modular Monolith** locally; add NGINX, Docker Compose, AWS, and monitoring in Phases 16–18.
- **MCP on Day 1:** Master standard Function/Tool Calling first, then add an MCP server in Phase 9 to expose ATS and Question Bank tools cleanly.

### B. Top Architectural Risks & Mitigations
| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| **Cross-Tenant Data Leak** | Company A views Company B's candidates or RAG chunks | Mandatory `company_id` extracted from verified JWT on every query + PostgreSQL Row-Level Security (RLS) in Phase 15 |
| **Remote Code Execution (RCE)** | Candidate code hacks backend or steals `.env` secrets | Never execute candidate code on FastAPI; use **Judge0** isolated containers with no internet & strict CPU/RAM/time caps |
| **Synchronous LLM Timeouts** | 10-page PDF parsing / report generation blocks HTTP >30s | Offload heavy AI tasks to **Redis + Background Workers**; track status (`PENDING -> PROCESSING -> COMPLETED -> FAILED`) |
| **Voice Interview Latency** | >1.5s delay breaks live conversation flow | Token-by-token LLM streaming -> sentence-by-sentence TTS + barge-in interruption handling |
| **AI Bias & Compliance Risk** | Unfair/unexplainable rejections | Zero biometric/emotion scoring (no gaze/tone/face analysis); require cited resume/transcript evidence + HR human override |

### C. Missing Requirements Added to the Blueprint
1. **Async Job Queue & Idempotency** (safe retries if Gemini/network fails mid-parsing).
2. **Prompt Versioning & Automated AI Evals** (golden dataset testing before changing screening prompts).
3. **Candidate Consent & GDPR Hard-Delete** (explicit consent for AI interviews/recordings + cascade deletion).
4. **Timezone-Safe Calendar Scheduling** (store UTC in DB, display local timezone in UI, `.ics` / calendar invites).
5. **Model Fallback & Per-Tenant Token Quotas** (prevent one tenant or model outage from breaking the platform).

---

## 3. Enterprise System Architecture

> **Tinglish Mental Model:**
> Think of the platform like a modern restaurant:
> - **Next.js Frontend** = Dining room & menu.
> - **FastAPI Backend** = Receptionist & waiter (validates requests, checks permissions, never cooks slow dishes at the counter).
> - **Redis + Workers** = Kitchen chefs cooking slow jobs (PDF parsing, embeddings, reports) asynchronously.
> - **PostgreSQL + pgvector** = Master ledger + semantic filing cabinet.
> - **Judge0 Sandbox** = Separate fireproof testing room outside the restaurant where candidate code runs safely.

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

## 4. Complete Technology Stack & Justification

| Layer | Technology | Problem Solved / Justification | Phase |
| :--- | :--- | :--- | :--- |
| **Frontend** | Next.js, React, TypeScript, Tailwind CSS, Shadcn UI | Type-safe App Router SSR/CSR UI; Shadcn gives accessible, customizable components you own | Phase 2 |
| **Backend** | Python 3.13, FastAPI, Pydantic v2 | Async-first API framework with automatic OpenAPI docs and strict schema validation | Phase 3 |
| **Database** | PostgreSQL, async SQLAlchemy, Alembic, `pgvector` | ACID relational integrity + vector similarity search in one DB with native `company_id` SQL filtering | Phase 4 & 7 |
| **Auth** | Clerk or Auth.js + JWT | Secure login, passwordless/OAuth, RBAC, and multi-tenant orgs without rolling error-prone custom crypto | Phase 4 |
| **File Storage** | AWS S3 (Local storage / MinIO in dev) | Durable object storage for PDFs and interview audio without bloating PostgreSQL | Phase 5 & 17 |
| **Parsing** | PyMuPDF (`fitz`), `pdfplumber`, OCR fallback | Fast PDF extraction (`PyMuPDF`) + multi-column/table accuracy (`pdfplumber`) + OCR for scanned PDFs | Phase 6 |
| **AI & Agents** | Gemini API (via `BaseLLMProvider`), LangChain, LangGraph, MCP | Model-agnostic gateway + structured JSON outputs + stateful cyclical interview graphs + standardized tool access | Phase 6–9 |
| **Speech & Live** | Whisper STT, TTS API, WebSockets, LiveKit / WebRTC | Real-time conversation events over WebSockets; LiveKit simplifies WebRTC media & TURN traversal | Phase 11 |
| **Code Sandbox** | Monaco Editor + Judge0 | VS Code browser IDE + isolated execution for Python, Java, JS, TS, C++, C#, Go, Rust | Phase 12 |
| **Async / Cache** | Redis + ARQ/Celery | Background task queue for AI pipelines, caching, rate limiting, and pub/sub | Phase 6 & 11 |
| **Testing** | Pytest, Playwright, Postman | Unit/integration/security API tests (`pytest`), E2E UI tests (`Playwright`), manual API collections | Phase 1–15 |
| **DevOps & Ops** | Docker, Compose, GitHub Actions, NGINX, AWS, Prometheus, Grafana | Reproducible containers, CI/CD, TLS proxy, cloud scale, metrics & structured JSON logs | Phase 16–18 |

---

## 5. Fresher Learning Roadmap (Now vs During vs Later)

### Must Learn NOW (Before/During Phases 1–3)
- **Advanced Python:** Type hints (`list[str]`, `Optional`), `async`/`await`, `Protocol` interfaces, Pydantic v2 `BaseModel` & `BaseSettings`, `.venv` virtual environments.
- **TypeScript Basics:** `interface`, `type`, generics, `async`/`await` in TS.
- **FastAPI & Next.js Fundamentals:** Dependency Injection (`Depends`), HTTP status codes, App Router layouts, Server vs Client components.
- **Secrets & Git Hygiene:** `.env` vs `.env.example`, `.gitignore`, feature branch workflow.

### Learn DURING Development (Phases 4–14)
- **PostgreSQL + Async SQLAlchemy + Alembic:** Joins, foreign keys, indexes, schema migrations, multi-tenant query scoping.
- **Auth & RBAC:** JWT anatomy (header, payload, signature), claims (`sub`, `role`, `company_id`), authorization guards.
- **AI Engineering Core:** Prompt design, Gemini Structured Outputs, Function/Tool Calling, Chunking, Embeddings, `pgvector` Cosine Similarity, RAG, LangGraph state machines, MCP servers.
- **Real-Time & Sandbox:** WebSockets, STT/TTS streaming, WebRTC/LiveKit, Redis queues, Judge0 API.

### Advanced Technologies to Learn LATER (Phases 15–18)
- **Security & Evals:** OWASP Top 10 checks, PostgreSQL Row-Level Security (RLS), Playwright E2E, RAG faithfulness/relevance evaluation.
- **DevOps & Cloud:** Multi-stage Dockerfiles, Docker Compose, GitHub Actions CI/CD, NGINX, AWS (S3, RDS, ECS/EC2), Prometheus + Grafana.

---

## 6. 10-Module System Breakdown

| Module | Scope & Features | Primary Roles |
| :--- | :--- | :--- |
| **1. Foundation & Core Architecture** | Workspace, `.env` config, structured logger, `BaseLLMProvider` Protocol, offline `MockLLMProvider` | All / Engineering |
| **2. Auth, RBAC & Multi-Tenancy** | Login/signup, JWT verification, RBAC permissions, Company tenants, invite flows | All 4 Roles |
| **3. ATS Core** | Companies, Jobs, Candidates, Applications, pipeline stages, Audit Logs | Company Admin, HR, Candidate |
| **4. File Storage & Resume Parsing** | Secure PDF upload (MIME/size checks), S3/local storage, PyMuPDF/pdfplumber + Gemini structured profile JSON | HR, Candidate |
| **5. RAG & AI Resume Screening** | Text chunking, embeddings, `pgvector`, JD-to-Resume matching, explainable scores with cited evidence | HR |
| **6. Interview Planning & Question Gen** | Resume-gap analysis, question bank RAG, technical/behavioral/situational interview blueprint | HR, AI Engine |
| **7. Real-Time AI Interview Engine** | LangGraph conversation loop, no-repeat memory, follow-ups, WebSockets, STT/TTS, WebRTC audio/video | Candidate, AI Engine |
| **8. Coding Assessment Sandbox** | Monaco Editor, Judge0 execution (8 languages), hidden test cases, AI Big-O & code quality review | Candidate, HR |
| **9. AI Evaluation, Reports & Dashboards** | Transcript communication analysis, explainable scorecards, HR override, Candidate & HR dashboards, Analytics | HR, Company Admin, Candidate |
| **10. Scheduling, Billing & Enterprise Ops** | Calendar slots, timezone handling, email alerts, subscriptions/quotas, Docker, CI/CD, AWS, Monitoring | Platform Admin, Company Admin, HR |

---

## 7. AI Engineering & Multi-Agent Architecture

### Understanding the Difference
- **Deterministic Service (No LLM):** Fixed logic (Email, Scheduling, STT, TTS).
- **LLM Workflow (Single / Chained Structured Call):** Fixed code steps calling an LLM with a strict Pydantic output schema (Resume Screening, Interview Planning, Question Gen, Transcript Analysis, Report Gen).
- **Stateful AI Agent (LangGraph Loop):** LLM inspects **State**, decides which **Tool** to invoke, observes results, and loops dynamically (Live Interviewer, Coding Evaluator).

### Mapping All 12 Requested Components
1. **Interview Conversation Agent** -> *LangGraph Stateful Agent*
2. **Coding Evaluation Agent** -> *LangGraph Agent + Judge0 Tool*
3. **Resume Screening Agent** -> *RAG + Structured LLM Pipeline*
4. **Interview Planning Agent** -> *Structured LLM Pipeline*
5. **Question Generation Agent** -> *RAG + Structured LLM Pipeline*
6. **Communication Analysis Agent** -> *Transcript-only Structured LLM Pipeline (zero audio/facial bias)*
7. **Report Generation Agent** -> *Structured Synthesis Pipeline*
8. **Analytics Agent** -> *Controlled Read-only Text-to-Metrics Pipeline*
9. **Speech-to-Text Service** -> *Whisper / Cloud STT Service*
10. **Text-to-Speech Service** -> *Cloud TTS Service*
11. **Scheduling Service** -> *Deterministic Calendar Service*
12. **Email Notification Service** -> *Deterministic Queue + Email Provider*

```mermaid
flowchart LR
    subgraph Orchestrator["LangGraph Interview State Machine"]
        State["Interview State (Resume, Plan, Asked Questions, Transcript, Stage)"]
        Planner["Interview Planner Node"]
        Interviewer["Conversation Agent Node"]
        ToolRouter{"Needs Tool?"}
        Tools["Tools / MCP Server (Question Bank RAG, Candidate Profile, Coding Trigger)"]
        Evaluator["Rubric & Transcript Evaluator Node"]
    end

    subgraph Gateway["Modular LLM Gateway"]
        Interface["BaseLLMProvider Protocol"]
        Gemini["Gemini Adapter (Initial)"]
        Future["Claude / OpenAI Adapter (Future)"]
    end

    State --> Planner
    Planner --> Interviewer
    Interviewer --> ToolRouter
    ToolRouter -- "Yes" --> Tools
    Tools --> Interviewer
    ToolRouter -- "Next Turn / End" --> Evaluator
    Evaluator --> State

    Planner -.-> Interface
    Interviewer -.-> Interface
    Evaluator -.-> Interface
    Interface --> Gemini
    Interface -.-> Future
```

---

## 8. Complete 12-Step RAG Architecture

We use RAG across **Resumes, Job Descriptions, Candidate Profiles, Interview Knowledge, and Technical Question Banks**.

1. **Document Ingestion:** Secure upload of PDF/DOCX/JSON with `company_id` metadata.
2. **Text Extraction:** `PyMuPDF` / `pdfplumber` (OCR fallback for scanned PDFs).
3. **Text Cleaning:** Strip headers/footers, normalize whitespace, preserve section headings (Experience, Skills, Education).
4. **Chunking:** Section-aware / recursive chunking (e.g., 400–600 tokens with overlap) keeping metadata (`company_id`, `source_type`, `source_id`, `page_num`).
5. **Embedding Generation:** Call `BaseLLMProvider.embed()` to turn chunks into dense vectors.
6. **Vector Storage:** Store text + metadata + `vector` column inside PostgreSQL `document_chunks` using `pgvector` (HNSW index).
7. **Similarity Search:** Convert query (e.g., Job Description skills) to vector and search cosine distance **strictly filtered by `WHERE company_id = :cid`**.
8. **Retrieval:** Fetch top-K relevant chunks (plus optional keyword/BM25 hybrid reranking).
9. **Context Construction:** Pack retrieved chunks with IDs (`[Chunk #12]`) into a grounded prompt template.
10. **LLM Response Generation:** Gemini generates structured screening scores or interview questions using *only* the supplied context.
11. **Source References:** Save exact chunk quotes & page numbers in `screening_results` so HR sees *why* a candidate matched.
12. **RAG Evaluation:** Measure retrieval recall, context relevance, and answer faithfulness against golden test cases.

```mermaid
flowchart LR
    PDF["Resume / JD / Question Bank"] --> Extract["Extract & Clean (PyMuPDF/pdfplumber)"]
    Extract --> Chunk["Section-Aware Chunking + Metadata"]
    Chunk --> Embed["Embedding Model"]
    Embed --> PGV[("PostgreSQL + pgvector (Filtered by company_id)")]

    Query["Screening Query / Interview Topic"] --> QEmbed["Query Embedding"]
    QEmbed --> Search["Cosine Similarity + company_id Filter"]
    PGV --> Search
    Search --> TopK["Top-K Grounded Chunks"]
    TopK --> Prompt["Context Builder + Strict JSON Schema"]
    Prompt --> LLM["Gemini LLM"]
    LLM --> Output["Explainable Output + Source Citations"]
```

---

## 9. Real-Time AI Interview System Architecture

### Interviewer Rules
- Introduces itself clearly and explains the interview structure (and privacy/AI notice).
- Greets the candidate and asks resume-grounded questions.
- Understands answers, probes deeper with contextual follow-ups, and tracks `asked_questions` in LangGraph state so it never repeats itself.
- Covers Technical, Behavioral (STAR), and Situational questions, plus triggers the Coding Assessment round when enabled.
- Outputs full timestamped transcripts and feeds the explainable Report Generator.

### Latency Management Strategy (Live Voice Mode)
1. **VAD (Voice Activity Detection):** Detect when candidate stops speaking immediately.
2. **Streaming STT:** Transcribe audio chunks as they arrive.
3. **Streaming LLM -> Sentence Chunking -> Streaming TTS:** Don't wait for the full paragraph from Gemini; as soon as sentence 1 finishes generating, send sentence 1 to TTS while Gemini streams sentence 2.
4. **Barge-In Support:** If the candidate interrupts, cancel current TTS playback cleanly via WebSocket signal.

```mermaid
sequenceDiagram
    participant C as Candidate Browser
    participant WS as FastAPI WebSocket / LiveKit
    participant STT as Whisper STT
    participant LG as LangGraph Interview Agent
    participant TTS as Text-to-Speech

    C->>WS: Streams audio answer
    WS->>STT: Audio frames
    STT-->>WS: Final transcript text
    WS->>LG: Append turn + invoke graph
    LG->>LG: Check state, no-repeat check, choose follow-up or next topic
    LG-->>WS: Stream response tokens (sentence by sentence)
    WS->>TTS: Stream sentence audio
    TTS-->>C: Play AI interviewer voice (< 1.5s latency target)
```

---

## 10. Isolated Coding Assessment Architecture

- **Supported Languages (8):** Python, Java, JavaScript, TypeScript, C++, C#, Go, Rust.
- **Frontend IDE:** **Monaco Editor** (syntax highlighting, language selector, sample & hidden test feedback).
- **Execution Engine:** **Judge0** running in isolated containers (no network access, read-only rootfs, strict CPU time & memory caps).
- **Flow:**
  1. Candidate submits code in Monaco -> `POST /assessments/{id}/submit`.
  2. FastAPI forwards code + test cases to **Judge0** (never runs `exec()` locally).
  3. Judge0 returns `stdout`, `stderr`, exit status, execution time (ms), and memory (KB) per test case.
  4. **Coding Evaluation Agent** inspects test pass rate + source code to generate explainable Time/Space Complexity (`Big-O`), edge-case coverage, and readability feedback.

---

## 11. Database & Multi-Tenant Architecture

Every tenant-scoped table enforces `company_id UUID NOT NULL REFERENCES companies(id)`.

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

    COMPANIES {
        uuid id PK
        string name
        string slug
        string plan_tier
        timestamp created_at
    }
    USERS {
        uuid id PK
        uuid company_id FK
        string email
        string role
        string auth_provider_id
    }
    JOBS {
        uuid id PK
        uuid company_id FK
        string title
        text description
        jsonb required_skills
        string status
    }
    CANDIDATES {
        uuid id PK
        uuid company_id FK
        string full_name
        string email
    }
    RESUMES {
        uuid id PK
        uuid company_id FK
        uuid candidate_id FK
        string s3_key
        text raw_text
        jsonb parsed_profile
    }
    DOCUMENT_CHUNKS {
        uuid id PK
        uuid company_id FK
        string source_type
        uuid source_id
        text content
        vector embedding
    }
    APPLICATIONS {
        uuid id PK
        uuid company_id FK
        uuid job_id FK
        uuid candidate_id FK
        string stage
    }
    INTERVIEWS {
        uuid id PK
        uuid company_id FK
        uuid application_id FK
        string status
        jsonb interview_plan
        timestamp scheduled_at
    }
    INTERVIEW_TURNS {
        uuid id PK
        uuid interview_id FK
        int turn_index
        string speaker
        text content
        string question_type
    }
    CODING_SUBMISSIONS {
        uuid id PK
        uuid interview_id FK
        string language
        text source_code
        jsonb judge0_result
        jsonb ai_review
    }
    INTERVIEW_REPORTS {
        uuid id PK
        uuid company_id FK
        uuid interview_id FK
        float overall_score
        jsonb rubric_breakdown
        boolean human_overridden
        text hr_notes
    }
```

---

## 12. Security, Privacy & Ethical AI Guardrails

- **Authentication & RBAC:** Verified JWTs on every protected route; role checks (`PLATFORM_ADMIN`, `COMPANY_ADMIN`, `RECRUITER`, `CANDIDATE`).
- **Multi-Tenant Isolation:** `company_id` derived exclusively from authenticated token/membership + PostgreSQL RLS defense-in-depth.
- **Secure File Uploads:** Validate file extension, magic bytes (real PDF header, not renamed `.exe`), max file size (e.g., 10 MB), random UUID S3 keys.
- **Injection & Web Protections:** SQLAlchemy parameterized queries (SQLi protection), React/Next.js escaping + CSP headers (XSS), SameSite/CSRF tokens where cookies apply, Redis rate limiting.
- **Encryption & Secrets:** TLS in transit, S3/RDS encryption at rest, secrets in `.env` locally & AWS Secrets Manager in prod.
- **Audit Logs:** Immutable append-only log of sensitive actions (role changes, candidate deletions, HR score overrides, data exports).
- **Ethical AI Rule:** Never infer candidate suitability from facial expressions, eye gaze, or voice characteristics. AI outputs are strictly explainable **decision-support** with mandatory human review/override capability.

---

## 13. DevOps, AWS Deployment & Monitoring

- **Local Development:** Python `.venv`, local Node.js, Docker Compose for PostgreSQL (`pgvector`), Redis, and Judge0.
- **CI/CD (GitHub Actions):** On every PR -> run Ruff/Mypy/ESLint -> run Pytest unit & integration tests -> build Docker images.
- **Production AWS Topology:**
  - **Edge:** Route 53 + CloudFront / ALB (HTTPS TLS) + NGINX
  - **Compute:** ECS Fargate (or EC2) running `web` (Next.js), `api` (FastAPI), `worker` (Redis queue), and `judge0` (isolated VPC subnet)
  - **Data:** Amazon RDS (PostgreSQL + `pgvector`), ElastiCache (Redis), Amazon S3 (resumes & audio)
  - **Observability:** Structured JSON logs (with `request_id`, `company_id`), Prometheus metrics (latency, 5xx errors, LLM token usage, queue depth), Grafana dashboards & alerts.

---

## 14. Complete 18-Phase Development Roadmap

| Phase | Name | Key Deliverable / Exit Gate |
| :--- | :--- | :--- |
| **1** | Programming & Architecture Foundation | Monorepo, `.env` hygiene, `config.py`, `logging.py`, `BaseLLMProvider` Protocol, `MockLLMProvider`, `pytest` passing |
| **2** | Frontend Foundation | Next.js + TypeScript + Tailwind + Shadcn UI shell & typed API client |
| **3** | Backend Foundation | FastAPI app factory, health endpoint, global error handlers, CORS, Frontend-to-Backend ping |
| **4** | Database & Authentication | PostgreSQL, async SQLAlchemy, Alembic migrations, Clerk/Auth.js JWT, RBAC & tenant guard |
| **5** | ATS Core Modules | Company, User, Job, Candidate, Application CRUD, S3/local file upload, Audit Logs |
| **6** | Resume Parsing & AI Screening | PyMuPDF/`pdfplumber`, Gemini Adapter, structured JSON resume profile, rubric screening |
| **7** | Embeddings & RAG | Chunking, Gemini embeddings, `pgvector` HNSW search scoped by `company_id`, citations, RAG evals |
| **8** | LangChain & LangGraph | Stateful graphs, nodes, conditional edges, memory checkpointing |
| **9** | Multi-Agent Architecture & MCP | Interview Planner + Question Gen + Tool Calling + MCP server for ATS/Question Bank |
| **10** | AI Interview System (Text) | Adaptive text interviewer: intro, resume probing, follow-ups, no-repeat memory |
| **11** | Speech & Real-Time Comm | WebSockets, Whisper STT, streaming TTS, WebRTC/LiveKit audio/video room |
| **12** | Coding Assessment | Monaco Editor, Judge0 sandbox (8 languages), test runner, AI complexity evaluation |
| **13** | AI Evaluation & Reports | Transcript communication analysis, explainable scorecards, HR/Candidate dashboards, override |
| **14** | Notifications & Scheduling | Calendar slots, timezones, async email notifications, subscriptions & quotas |
| **15** | Security & Automated Testing | OWASP & tenant-leak tests, full Pytest suite, Playwright E2E tests |
| **16** | Docker & CI/CD | Multi-stage Dockerfiles, Docker Compose stack, GitHub Actions pipeline |
| **17** | AWS Deployment | S3, RDS, ECS/EC2, ALB/NGINX, HTTPS, Secrets Manager |
| **18** | Monitoring & Prod Hardening | Structured JSON logs, Prometheus, Grafana dashboards, alerting & runbooks |

---

## 15. Project Folder Structure

```text
ai-hiring-platform/
├── .github/workflows/          # CI/CD pipelines (Phase 16)
├── docs/                       # Module BRD, SRS, TDD, ER & Architecture diagrams
├── infra/                      # Docker, NGINX, Prometheus, Grafana configs
├── apps/
│   ├── web/                    # Next.js + TypeScript + Tailwind + Shadcn UI
│   │   ├── src/app/
│   │   ├── src/components/
│   │   ├── src/lib/
│   │   └── src/types/
│   └── api/                    # FastAPI Modular Monolith
│       ├── app/
│       │   ├── core/           # config.py, logging.py, security.py, db.py
│       │   ├── ai/             # base.py (Protocol), adapters/, rag/, langgraph/, mcp/
│       │   ├── modules/        # auth, companies, jobs, candidates, interviews, assessments, reports
│       │   │   └── <module>/   # router.py, schemas.py, service.py, repository.py, models.py
│       │   ├── workers/        # Redis async background jobs
│       │   └── main.py
│       ├── alembic/
│       ├── tests/              # unit/, integration/, security/
│       └── pyproject.toml
├── .env.example
├── .gitignore
├── AI_HIRING_PLATFORM_COMPLETE_GUIDE.md
├── PROJECT_BLUEPRINT.md
└── README.md
```

---

## 16. Mandatory 14-Point Teaching & 20-Step Module Rules

### Every Concept Must Explain All 14 Points
1. What is it? 2. Why do we need it? 3. What problem does it solve? 4. How does it work internally? 5. Important components 6. Types 7. Real company usage 8. Project usage 9. Architecture (Mermaid) 10. Practical example 11. Line-by-line code explanation 12. Real-world use cases 13. Common mistakes 14. Interview Q&As (plus simple English & Tinglish analogies where helpful).

### Every Module Follows Steps 1–20 in Order
1. Business Requirements • 2. Functional Requirements • 3. Non-Functional Requirements • 4. User Stories • 5. Acceptance Criteria • 6. Tech Selection & Justification • 7. Database Design • 8. ER Diagram • 9. Architecture Diagram • 10. Folder Structure • 11. API Design • 12. Backend Development • 13. Frontend Development • 14. AI Integration • 15. Unit Testing • 16. Integration Testing • 17. Security Testing • 18. Documentation • 19. Code Review • 20. Module Completion Checklist.

---

## 17. IDE Onboarding Prompt & Current Status

- **Completed:** Root setup (`README.md`, `.gitignore`, `.env.example`, `PROJECT_BLUEPRINT.md`, `AI_HIRING_PLATFORM_COMPLETE_GUIDE.md`), Module 1 doc (`docs/modules/01-foundation.md`), Phase 1 Steps 1–11.
- **Next Step:** Phase 1 Steps 12–20 (`apps/api` `.venv`, `pyproject.toml`, `config.py`, `logging.py`, `base.py`, `mock_provider.py`, and passing `pytest` unit tests).

**Paste this prompt when opening `d:\RAG` in your IDE:**
```text
Read @AI_HIRING_PLATFORM_COMPLETE_GUIDE.md and @docs/modules/01-foundation.md.
Act as my Senior AI Engineering Mentor (I am a fresher). Follow the 14-point teaching framework and the 20-step module workflow strictly.
Phase 1 Steps 1-11 are complete. Teach me and walk me step-by-step through Phase 1 Steps 12-20 (setting up apps/api with .venv, pyproject.toml, config.py, logging.py, base.py BaseLLMProvider Protocol, mock_provider.py, and pytest unit tests). Explain every file line by line and wait for my validation before Phase 2.
```
