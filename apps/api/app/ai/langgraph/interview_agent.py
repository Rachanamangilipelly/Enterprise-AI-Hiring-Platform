"""Stateful LangGraph Interview Conversation Agent with no-repeat memory & follow-ups."""

from typing import Any, Literal, TypedDict

from langgraph.graph import END, StateGraph

from app.ai.base import BaseLLMProvider, LLMMessage


class InterviewGraphState(TypedDict, total=False):
    """State persisted across adaptive interview turns."""

    interview_id: str
    company_id: str
    job_title: str
    candidate_name: str
    resume_context: str
    planned_questions: list[dict[str, Any]]
    asked_questions: list[str]
    transcript: list[dict[str, str]]
    latest_candidate_message: str
    current_stage: str
    next_action: Literal["INTRO", "FOLLOW_UP", "NEXT_PLANNED", "CLOSING"]
    selected_prompt_question: str
    question_type: str
    ai_reply: str
    is_completed: bool


def _is_short_or_shallow(answer: str) -> bool:
    words = [w for w in answer.strip().split() if w]
    return 0 < len(words) < 12


def build_interview_graph(llm: BaseLLMProvider):
    """Compile a LangGraph state machine for adaptive, non-repeating AI interviews."""

    async def inspect_state(state: InterviewGraphState) -> InterviewGraphState:
        transcript = state.get("transcript", [])
        asked = list(state.get("asked_questions", []))
        planned = state.get("planned_questions", [])
        latest_msg = (state.get("latest_candidate_message") or "").strip()

        if not transcript and not latest_msg:
            return {
                "next_action": "INTRO",
                "current_stage": "INTRO",
                "question_type": "INTRO",
                "is_completed": False,
            }

        # Check if we already asked a follow-up on the last AI turn
        last_ai_turns = [t for t in transcript if t.get("speaker") == "AI"]
        last_q_type = last_ai_turns[-1].get("question_type", "") if last_ai_turns else ""

        if latest_msg and _is_short_or_shallow(latest_msg) and last_q_type != "FOLLOW_UP":
            return {
                "next_action": "FOLLOW_UP",
                "current_stage": "PROBING",
                "question_type": "FOLLOW_UP",
                "is_completed": False,
            }

        # Find next unasked planned question (strict no-repeat check)
        asked_lower = {q.strip().lower() for q in asked}
        remaining = [
            q for q in planned if str(q.get("question", "")).strip().lower() not in asked_lower
        ]

        if remaining and len(asked) < 5:
            next_q = remaining[0]
            return {
                "next_action": "NEXT_PLANNED",
                "current_stage": str(next_q.get("category", "TECHNICAL")),
                "question_type": str(next_q.get("category", "TECHNICAL")),
                "selected_prompt_question": str(next_q.get("question", "")),
                "is_completed": False,
            }

        return {
            "next_action": "CLOSING",
            "current_stage": "CLOSING",
            "question_type": "CLOSING",
            "is_completed": True,
        }

    async def generate_turn(state: InterviewGraphState) -> InterviewGraphState:
        action = state.get("next_action", "INTRO")
        job_title = state.get("job_title", "Software Engineer")
        candidate_name = state.get("candidate_name", "Candidate")
        resume_ctx = (state.get("resume_context") or "")[:1500]
        latest_msg = state.get("latest_candidate_message") or ""
        asked = list(state.get("asked_questions", []))

        if action == "INTRO":
            messages = [
                LLMMessage(
                    role="system",
                    content=(
                        "You are an ethical, welcoming AI Technical Interviewer. Introduce yourself, "
                        "mention the AI-assisted review disclosure, outline the interview format, "
                        "and ask the first turn opening question grounded in the candidate's resume."
                    ),
                ),
                LLMMessage(
                    role="user",
                    content=(
                        f"First turn for candidate {candidate_name} applying for {job_title}. "
                        f"Ask them to introduce yourself and walk through a relevant project.\n"
                        f"Resume context: {resume_ctx}"
                    ),
                ),
            ]
            resp = await llm.generate_text(messages, temperature=0.3)
            reply = resp.text
            asked.append("Opening project & background introduction")
            return {"ai_reply": reply, "asked_questions": asked}

        if action == "FOLLOW_UP":
            messages = [
                LLMMessage(
                    role="system",
                    content=(
                        "You are an adaptive AI Technical Interviewer. Ask a concise, constructive "
                        "follow-up probe to clarify depth, trade-offs, or metrics without repeating prior questions."
                    ),
                ),
                LLMMessage(
                    role="user",
                    content=(
                        f"Candidate answered: '{latest_msg}'.\n"
                        f"Ask a targeted follow-up probe.\n"
                        f"Already asked: {asked}"
                    ),
                ),
            ]
            resp = await llm.generate_text(messages, temperature=0.25)
            return {"ai_reply": resp.text, "asked_questions": asked}

        if action == "NEXT_PLANNED":
            planned_q = state.get("selected_prompt_question", "").strip()
            messages = [
                LLMMessage(
                    role="system",
                    content=(
                        "Acknowledge the candidate's previous answer briefly and transition smoothly "
                        "to the exact next planned question below. Do not repeat earlier questions."
                    ),
                ),
                LLMMessage(
                    role="user",
                    content=(
                        f"Candidate's last answer: '{latest_msg[:800]}'\n"
                        f"Next question to ask verbatim or naturally: {planned_q}"
                    ),
                ),
            ]
            resp = await llm.generate_text(messages, temperature=0.2)
            reply = (
                resp.text
                if planned_q.lower() in resp.text.lower()
                else f"Thank you for that detail. {planned_q}"
            )
            if planned_q:
                asked.append(planned_q)
            return {"ai_reply": reply, "asked_questions": asked}

        # CLOSING
        messages = [
            LLMMessage(
                role="system",
                content="Politely conclude the interview and explain that HR will review the explainable scorecard.",
            ),
            LLMMessage(
                role="user",
                content=f"Closing statement for {candidate_name} interviewing for {job_title}. Conclude session.",
            ),
        ]
        resp = await llm.generate_text(messages, temperature=0.2)
        return {"ai_reply": resp.text, "asked_questions": asked, "is_completed": True}

    graph = StateGraph(InterviewGraphState)
    graph.add_node("inspect_state", inspect_state)
    graph.add_node("generate_turn", generate_turn)
    graph.set_entry_point("inspect_state")
    graph.add_edge("inspect_state", "generate_turn")
    graph.add_edge("generate_turn", END)
    return graph.compile()
