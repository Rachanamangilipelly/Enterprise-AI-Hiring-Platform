"""Stateful LangGraph Coding Evaluation Agent combining Judge0 results + AI code review."""

from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from app.ai.base import BaseLLMProvider, CodingReviewOutput
from app.ai.pipelines.hiring_pipelines import review_coding_submission


class CodingEvalState(TypedDict, total=False):
    """State for the LangGraph coding assessment evaluation loop."""

    problem_title: str
    language: str
    source_code: str
    passed_tests: int
    total_tests: int
    judge0_result: dict[str, Any]
    ai_review: dict[str, Any]


def build_coding_eval_graph(llm: BaseLLMProvider):
    """Compile a LangGraph workflow that evaluates sandbox execution + Big-O quality."""

    async def evaluate_code_node(state: CodingEvalState) -> CodingEvalState:
        review: CodingReviewOutput = await review_coding_submission(
            llm,
            problem_title=state.get("problem_title", "Algorithm Challenge"),
            language=state.get("language", "python"),
            source_code=state.get("source_code", ""),
            passed_tests=int(state.get("passed_tests", 0)),
            total_tests=int(state.get("total_tests", 1)),
        )
        return {"ai_review": review.model_dump()}

    graph = StateGraph(CodingEvalState)
    graph.add_node("evaluate_code", evaluate_code_node)
    graph.set_entry_point("evaluate_code")
    graph.add_edge("evaluate_code", END)
    return graph.compile()
