# Module 1: Programming & Architecture Foundation (Phase 1)

## 1. Business Requirements Document (BRD)
- **Objective:** Establish a clean, scalable, secure engineering foundation before writing feature code.
- **Problem:** Startups and freshers often dump all code into single files, hardcode API keys, and mix business rules with database/AI SDK code—causing costly rewrites later.
- **Outcome:** A standardized monorepo, secrets hygiene, modular architecture boundaries, and a provider-agnostic LLM interface (`BaseLLMProvider`).

## 2. Software Requirements Specification (SRS)
### Functional Requirements
- **FR-1.1:** Project must separate frontend (`apps/web`), backend (`apps/api`), documentation (`docs/`), and infrastructure (`infra/`).
- **FR-1.2:** Application configuration must load strictly from environment variables via a typed settings loader.
- **FR-1.3:** Logging must output structured key-value/JSON logs with request/context metadata.
- **FR-1.4:** LLM interactions must go through an abstract interface (`BaseLLMProvider`) so Gemini, OpenAI, or Claude can be swapped without modifying domain logic.

### Non-Functional Requirements
- **NFR-1.1 (Security):** Zero secrets committed to Git (`.gitignore` + `.env.example` enforced).
- **NFR-1.2 (Maintainability):** Strict separation of concerns (`Router -> Service -> Repository -> Model`) and SOLID principles.
- **NFR-1.3 (Testability):** Core business/AI abstractions must be testable offline using a `MockLLMProvider` without spending API tokens.

## 3. User Stories & Acceptance Criteria
- **Story 1:** As a developer, I want a clear folder structure and `.env.example` so I can set up the project safely in under 5 minutes.
  - **AC:** `.env` is ignored by Git; `.env.example` documents all variables.
- **Story 2:** As an AI Engineer, I want a `BaseLLMProvider` contract so switching from Gemini to another LLM does not break screening or interview modules.
  - **AC:** A `MockLLMProvider` passes unit tests using the exact same interface future Gemini adapters will implement.

## 4. Architecture & Design (Module 1)
```mermaid
flowchart LR
    Caller["Domain Service (e.g., Resume Screening)"] --> Interface["BaseLLMProvider (Python Protocol)"]
    Interface --> Mock["MockLLMProvider (Unit Tests / Offline)"]
    Interface --> Gemini["GeminiProvider (Phase 6)"]
    Interface -.-> Future["Claude / OpenAI Provider (Future)"]
```

## 5. Module Completion Checklist
- [x] Workspace initialized (`README.md`, `.gitignore`, `.env.example`)
- [x] Module 1 Documentation created
- [ ] Local Python, Node.js, and Git verified
- [ ] Phase 1 Python foundation package (`config`, `logger`, `llm_protocol`) implemented
- [ ] Unit tests written and passing with `pytest`
- [ ] Code Review & learner sign-off
