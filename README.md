# Enterprise AI Hiring Platform

An enterprise-grade, multi-tenant **ATS + AI Resume Screening + Adaptive AI Interview + Isolated Coding Assessment + Explainable HR Reporting** SaaS platform.

## Architecture Style
- **Modular Monolith Backend:** Python (FastAPI, Pydantic, Async SQLAlchemy, LangGraph, MCP)
- **Typed Frontend:** Next.js, React, TypeScript, Tailwind CSS
- **Database & Vector Store:** PostgreSQL + `pgvector` (with SQLite + JSON vector fallback for zero-Docker local dev; strict `company_id` tenant isolation)
- **Async Workers:** Redis + Background Job Tracker (`PENDING -> PROCESSING -> COMPLETED -> FAILED`)
- **Isolated Code Execution:** Judge0 Sandbox (8 languages: Python, Java, JS, TS, C++, C#, Go, Rust)

## Development Phases
- [x] Phase 1: Programming and Architecture Foundation
- [x] Phase 2: Frontend Foundation
- [x] Phase 3: Backend Foundation
- [x] Phase 4: Database and Authentication
- [x] Phase 5: ATS Core Modules
- [x] Phase 6: Resume Parsing and AI Screening
- [x] Phase 7: Embeddings and RAG
- [x] Phase 8: LangChain and LangGraph
- [x] Phase 9: Multi-Agent Architecture and MCP
- [x] Phase 10: AI Interview System (Text)
- [x] Phase 11: Speech and Real-Time Communication (WebSockets, STT/TTS, LiveKit tokens)
- [x] Phase 12: Coding Assessment (8-Language Editor + Judge0)
- [x] Phase 13: AI Evaluation and Reports (Explainable Scorecards + HR Override)
- [x] Phase 14: Notifications and Scheduling (`.ics` + Email + Quotas)
- [x] Phase 15: Security and Automated Testing (Unit, Integration, Multi-Tenant & RBAC tests)
- [x] Phase 16: Docker and CI/CD (Dockerfiles, Compose, GitHub Actions)
- [x] Phase 17: Deployment & Edge Reverse Proxy (NGINX + Standalone builds)
- [x] Phase 18: Monitoring and Production Hardening (Structured JSON logs, `/metrics`, Prometheus)

## Quick Start
1. Backend API: `cd apps/api && .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000`
2. Frontend Web: `cd apps/web && npm run dev`
3. Architecture & Ops Runbook: [`docs/ARCHITECTURE_AND_OPS.md`](./docs/ARCHITECTURE_AND_OPS.md)
