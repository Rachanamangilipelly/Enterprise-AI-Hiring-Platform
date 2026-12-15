"""LangGraph stateful adaptive Interview Conversation Agent & Coding Evaluation Agent."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.ai.base import BaseLLMProvider, CodingReviewOutput, LLMMessage


class InterviewGraphState(TypedDict):
    """State passed across LangGraph interview nodes."""

    job_title: str
    resume_summary: str
    plan_questions: list[dict[str, str]]
    asked_questions: list[str]
    transcript: list[dict[str, str]]
    turn_count: int
    max_turns: int
    current_question_type: str
    last_ai_message: str
    completed: bool


def build_interview_graph(llm: BaseLLMProvider):
    """Compile a LangGraph StateGraph controlling adaptive interview turns without repeats."""

    async def intro_node(state: InterviewGraphState) -> dict:
        prompt = (
            f"First turn of interview for {state['job_title']}. "
            "Introduce yourself, state the AI-assisted transparency notice, and ask an opening question "
            f"grounded in this resume summary: {state['resume_summary'][:500]}"
        )
        resp = await llm.generate_text(
            [
                LLMMessage(
                    role="system",
                    content="You are a professional, unbiased AI technical interviewer.",
                ),
                LLMMessage(role="user", content=prompt),
            ]
        )
        asked = list(state["asked_questions"]) + [resp.text]
        return {
            "last_ai_message": resp.text,
            "asked_questions": asked,
            "current_question_type": "INTRO",
            "turn_count": state["turn_count"] + 1,
            "completed": False,
        }

    async def adaptive_question_node(state: InterviewGraphState) -> dict:
        asked_set = {q.strip().lower() for q in state["asked_questions"]}
        remaining = [
            q
            for q in state["plan_questions"]
            if q.get("question", "").strip().lower() not in asked_set
        ]

        last_candidate = ""
        for item in reversed(state["transcript"]):
            if item.get("speaker") == "CANDIDATE":
                last_candidate = item.get("content", "")
                break

        # Alternate between contextual follow-up probes and remaining planned questions
        if last_candidate and state["turn_count"] % 2 == 1 and len(last_candidate) > 25:
            prompt = (
                f"Generate one concise follow-up probe (do NOT repeat prior questions) based on the "
                f"candidate's answer: '{last_candidate[:500]}'.\n"
                f"Already asked: {state['asked_questions']}"
            )
            resp = await llm.generate_text(
                [
                    LLMMessage(role="system", content="Ask one deep, fair technical follow-up."),
                    LLMMessage(role="user", content=prompt),
                ]
            )
            next_q = resp.text
            q_type = "FOLLOW_UP"
        elif remaining:
            picked = remaining[0]
            next_q = picked["question"]
            q_type = picked.get("category", "TECHNICAL")
        else:
            next_q = (
                f"To wrap up our {state['job_title']} discussion, what kind of engineering impact "
                "are you most excited to drive in your next role?"
            )
            q_type = "SITUATIONAL"

        asked = list(state["asked_questions"]) + [next_q]
        return {
            "last_ai_message": next_q,
            "asked_questions": asked,
            "current_question_type": q_type,
            "turn_count": state["turn_count"] + 1,
            "completed": False,
        }

    async def closing_node(state: InterviewGraphState) -> dict:
        resp = await llm.generate_text(
            [
                LLMMessage(role="system", content="Politely conclude the AI interview."),
                LLMMessage(
                    role="user",
                    content="Closing turn: thank the candidate and explain next steps with HR.",
                ),
            ]
        )
        return {
            "last_ai_message": resp.text,
            "current_question_type": "CLOSING",
            "completed": True,
        }

    def route_turn(state: InterviewGraphState) -> str:
        if state["turn_count"] == 0:
            return "intro"
        if state["turn_count"] >= state["max_turns"]:
            return "closing"
        return "adaptive"

    graph = StateGraph(InterviewGraphState)
    graph.add_node("intro", intro_node)
    graph.add_node("adaptive", adaptive_question_node)
    graph.add_node("closing", closing_node)

    graph.add_conditional_edges(
        START,
        route_turn,
        {
            "intro": "intro",
            "adaptive": "adaptive",
            "closing": "closing",
        },
    )
    graph.add_edge("intro", END)
    graph.add_edge("adaptive", END)
    graph.add_edge("closing", END)
    return graph.compile()


async def evaluate_coding_submission(
    llm: BaseLLMProvider,
    language: str,
    problem_title: str,
    source_code: str,
    passed_tests: int,
    total_tests: int,
) -> CodingReviewOutput:
    """Coding Evaluation Agent reviewing Judge0 test outcomes and complexity."""
    prompt = (
        f"LANGUAGE: {language}\n"
        f"PROBLEM: {problem_title}\n"
        f"PASSED_TESTS: {passed_tests}/{total_tests}\n"
        f"SOURCE_CODE:\n{source_code[:6000]}"
    )
    return await llm.generate_structured(
        messages=[
            LLMMessage(
                role="system",
                content=(
                    "Analyze time/space Big-O complexity, edge case handling, and code clarity "
                    "based strictly on the submitted source code and test results."
                ),
            ),
            LLMMessage(role="user", content=prompt),
        ],
        response_schema=CodingReviewOutput,
    )
