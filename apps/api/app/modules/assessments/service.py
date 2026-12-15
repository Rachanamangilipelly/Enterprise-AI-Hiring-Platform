"""Coding assessment service combining Judge0 sandbox execution + LangGraph code review."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.factory import get_llm_provider
from app.ai.langgraph.coding_agent import build_coding_eval_graph
from app.core.exceptions import NotFoundError
from app.core.security import CurrentUser
from app.modules.assessments.judge0 import Judge0Client
from app.modules.assessments.models import CodingChallenge, CodingSubmission
from app.modules.assessments.repository import AssessmentRepository
from app.modules.assessments.schemas import (
    CodingChallengeCreateRequest,
    CodingChallengeResponse,
    CodingSubmissionResponse,
    CodingSubmitRequest,
)
from app.modules.companies.repository import consume_ai_quota, record_audit_event


def _to_challenge_response(c: CodingChallenge) -> CodingChallengeResponse:
    sample_cases = [tc for tc in c.test_cases if not tc.get("is_hidden", False)]
    return CodingChallengeResponse(
        id=c.id,
        company_id=c.company_id,
        title=c.title,
        description=c.description,
        difficulty=c.difficulty,
        starter_code=c.starter_code,
        sample_test_cases=sample_cases,
        total_test_cases=len(c.test_cases),
        created_at=c.created_at,
    )


def _to_submission_response(s: CodingSubmission) -> CodingSubmissionResponse:
    return CodingSubmissionResponse(
        id=s.id,
        company_id=s.company_id,
        interview_id=s.interview_id,
        application_id=s.application_id,
        challenge_id=s.challenge_id,
        language=s.language,
        source_code=s.source_code,
        passed_tests=s.passed_tests,
        total_tests=s.total_tests,
        judge0_result=s.judge0_result,
        ai_review=s.ai_review,
        created_at=s.created_at,
    )


class AssessmentService:
    """Manages coding challenges, isolated Judge0 execution, and LangGraph code reviews."""

    def __init__(self, repo: AssessmentRepository | None = None) -> None:
        self.repo = repo or AssessmentRepository()
        self.judge0 = Judge0Client()

    async def create_challenge(
        self, db: AsyncSession, actor: CurrentUser, payload: CodingChallengeCreateRequest
    ) -> CodingChallengeResponse:
        challenge = CodingChallenge(
            company_id=actor.company_id,
            title=payload.title.strip(),
            description=payload.description.strip(),
            difficulty=payload.difficulty,
            starter_code=payload.starter_code
            or {
                "python": "def solve(nums, target):\n    # Write your solution here\n    return []\n",
                "javascript": "function solve(nums, target) {\n  return [];\n}\n",
                "typescript": "export function solve(nums: number[], target: number): number[] {\n  return [];\n}\n",
                "java": "class Solution {\n  public int[] solve(int[] nums, int target) { return new int[]{}; }\n}\n",
                "cpp": "#include <vector>\nstd::vector<int> solve(std::vector<int>& nums, int target) { return {}; }\n",
                "csharp": "public class Solution { public int[] Solve(int[] nums, int target) { return new int[0]; } }\n",
                "go": "package main\nfunc solve(nums []int, target int) []int { return []int{} }\n",
                "rust": "pub fn solve(_nums: Vec<i32>, _target: i32) -> Vec<i32> { vec![] }\n",
            },
            test_cases=[tc.model_dump() for tc in payload.test_cases],
        )
        await self.repo.create_challenge(db, challenge)
        await db.commit()
        await db.refresh(challenge)
        return _to_challenge_response(challenge)

    async def list_challenges(
        self, db: AsyncSession, company_id: str
    ) -> list[CodingChallengeResponse]:
        items = await self.repo.list_challenges(db, company_id)
        if not items:
            # Seed a clean default challenge for the tenant on first access
            default_ch = CodingChallenge(
                company_id=company_id,
                title="Two Sum (Target Pair Indices)",
                description=(
                    "Given an array of integers nums and an integer target, return indices of the "
                    "two numbers such that they add up to target in O(n) time."
                ),
                difficulty="MEDIUM",
                starter_code={
                    "python": "def two_sum(nums: list[int], target: int) -> list[int]:\n    seen = {}\n    for i, n in enumerate(nums):\n        if target - n in seen:\n            return [seen[target - n], i]\n        seen[n] = i\n    return []\n",
                    "typescript": "export function twoSum(nums: number[], target: number): number[] {\n  return [];\n}\n",
                    "javascript": "function twoSum(nums, target) {\n  return [];\n}\n",
                    "java": "class Solution {\n  public int[] twoSum(int[] nums, int target) { return new int[]{}; }\n}\n",
                    "cpp": "#include <vector>\nstd::vector<int> twoSum(std::vector<int>& nums, int target) { return {}; }\n",
                    "csharp": "public class Solution { public int[] TwoSum(int[] nums, int target) { return new int[0]; } }\n",
                    "go": "package main\nfunc twoSum(nums []int, target int) []int { return []int{} }\n",
                    "rust": "pub fn two_sum(_nums: Vec<i32>, _target: i32) -> Vec<i32> { vec![] }\n",
                },
                test_cases=[
                    {"stdin": "[2,7,11,15]\n9", "expected_stdout": "[0, 1]", "is_hidden": False},
                    {"stdin": "[3,2,4]\n6", "expected_stdout": "[1, 2]", "is_hidden": True},
                ],
            )
            await self.repo.create_challenge(db, default_ch)
            await db.commit()
            await db.refresh(default_ch)
            items = [default_ch]
        return [_to_challenge_response(c) for c in items]

    async def submit_code(
        self, db: AsyncSession, actor: CurrentUser, payload: CodingSubmitRequest
    ) -> CodingSubmissionResponse:
        challenge = await self.repo.get_challenge(db, actor.company_id, payload.challenge_id)
        if challenge is None:
            raise NotFoundError("Coding challenge not found")

        await consume_ai_quota(db, actor.company_id, units=1)

        exec_result = await self.judge0.execute_test_cases(
            language=payload.language,
            source_code=payload.source_code,
            test_cases=challenge.test_cases,
        )
        passed = int(exec_result.get("passed", 0))
        total = int(exec_result.get("total", 0))

        graph = build_coding_eval_graph(get_llm_provider())
        eval_state = await graph.ainvoke(
            {
                "problem_title": challenge.title,
                "language": payload.language,
                "source_code": payload.source_code,
                "passed_tests": passed,
                "total_tests": total,
                "judge0_result": exec_result,
            }
        )

        submission = CodingSubmission(
            company_id=actor.company_id,
            interview_id=payload.interview_id,
            application_id=payload.application_id,
            challenge_id=challenge.id,
            language=payload.language,
            source_code=payload.source_code,
            passed_tests=passed,
            total_tests=total,
            judge0_result=exec_result,
            ai_review=eval_state.get("ai_review", {}),
        )
        await self.repo.create_submission(db, submission)
        await record_audit_event(
            db,
            company_id=actor.company_id,
            actor_user_id=actor.user_id,
            action="CODING_ASSESSMENT_SUBMITTED",
            resource_type="coding_submission",
            resource_id=submission.id,
            details={"language": payload.language, "passed": passed, "total": total},
            summary=f"Submitted {payload.language} solution ({passed}/{total} tests passed)",
        )
        await db.commit()
        await db.refresh(submission)
        return _to_submission_response(submission)

    async def list_submissions(
        self,
        db: AsyncSession,
        company_id: str,
        interview_id: str | None = None,
        application_id: str | None = None,
    ) -> list[CodingSubmissionResponse]:
        rows = await self.repo.list_submissions(
            db, company_id, interview_id=interview_id, application_id=application_id
        )
        return [_to_submission_response(s) for s in rows]
