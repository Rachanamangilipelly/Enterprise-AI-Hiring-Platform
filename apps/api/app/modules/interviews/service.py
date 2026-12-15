"""Interview scheduling, LangGraph adaptive execution, and transcript management."""

from datetime import UTC

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.factory import get_llm_provider
from app.ai.langgraph.interview_agent import build_interview_graph
from app.ai.pipelines.hiring_pipelines import generate_interview_plan
from app.core.exceptions import AppError, NotFoundError
from app.core.models_base import utc_now
from app.core.security import CurrentUser, Role
from app.modules.applications.repository import ApplicationRepository
from app.modules.candidates.repository import CandidateRepository
from app.modules.companies.repository import consume_ai_quota, record_audit_event
from app.modules.interviews.models import Interview, InterviewTurn
from app.modules.interviews.repository import InterviewRepository
from app.modules.interviews.schemas import (
    InterviewResponse,
    InterviewScheduleRequest,
    InterviewTurnCreateRequest,
    InterviewTurnReplyResponse,
    InterviewTurnResponse,
)
from app.modules.jobs.repository import JobRepository
from app.modules.notifications.service import build_ics_invite, send_notification


def _to_turn_response(t: InterviewTurn) -> InterviewTurnResponse:
    return InterviewTurnResponse(
        id=t.id,
        interview_id=t.interview_id,
        turn_index=t.turn_index,
        speaker=t.speaker,
        content=t.content,
        question_type=t.question_type,
        created_at=t.created_at,
    )


class InterviewService:
    """Orchestrates interview scheduling, LangGraph turns, and notifications."""

    def __init__(self, repo: InterviewRepository | None = None) -> None:
        self.repo = repo or InterviewRepository()
        self.app_repo = ApplicationRepository()
        self.job_repo = JobRepository()
        self.cand_repo = CandidateRepository()

    async def _build_response(
        self, db: AsyncSession, interview: Interview, include_turns: bool = True
    ) -> InterviewResponse:
        app_row = await self.app_repo.get(db, interview.company_id, interview.application_id)
        job = await self.job_repo.get(db, interview.company_id, app_row.job_id) if app_row else None
        cand = (
            await self.cand_repo.get_candidate(db, interview.company_id, app_row.candidate_id)
            if app_row
            else None
        )
        turns = (
            await self.repo.list_turns(db, interview.company_id, interview.id)
            if include_turns
            else []
        )
        return InterviewResponse(
            id=interview.id,
            company_id=interview.company_id,
            application_id=interview.application_id,
            status=interview.status,
            mode=interview.mode,
            scheduled_at=interview.scheduled_at,
            timezone=interview.timezone,
            interview_plan=interview.interview_plan,
            current_stage=interview.current_stage,
            asked_questions=interview.asked_questions,
            turns=[_to_turn_response(t) for t in turns],
            candidate_name=cand.full_name if cand else "",
            job_title=job.title if job else "",
            started_at=interview.started_at,
            completed_at=interview.completed_at,
            created_at=interview.created_at,
        )

    async def schedule_interview(
        self, db: AsyncSession, actor: CurrentUser, payload: InterviewScheduleRequest
    ) -> InterviewResponse:
        app_row = await self.app_repo.get(db, actor.company_id, payload.application_id)
        if app_row is None:
            raise NotFoundError("Application not found")

        scheduled_utc = payload.scheduled_at
        if scheduled_utc is not None:
            if scheduled_utc.tzinfo is None:
                scheduled_utc = scheduled_utc.replace(tzinfo=UTC)
            else:
                scheduled_utc = scheduled_utc.astimezone(UTC)

        interview = Interview(
            company_id=actor.company_id,
            application_id=app_row.id,
            mode=payload.mode,
            scheduled_at=scheduled_utc or utc_now(),
            timezone=payload.timezone,
            status="SCHEDULED",
        )
        await self.repo.create(db, interview)
        app_row.stage = "INTERVIEW_SCHEDULED"

        cand = await self.cand_repo.get_candidate(db, actor.company_id, app_row.candidate_id)
        job = await self.job_repo.get(db, actor.company_id, app_row.job_id)
        if cand is not None:
            await send_notification(
                db,
                company_id=actor.company_id,
                recipient_email=cand.email,
                subject=f"AI Interview Scheduled: {job.title if job else 'Role'}",
                body=(
                    f"Hi {cand.full_name},\n\nYour {payload.mode} AI interview is scheduled "
                    f"for {interview.scheduled_at.isoformat()} ({payload.timezone})."
                ),
            )

        await record_audit_event(
            db,
            company_id=actor.company_id,
            actor_user_id=actor.user_id,
            action="INTERVIEW_SCHEDULED",
            resource_type="interview",
            resource_id=interview.id,
            summary=f"Scheduled {payload.mode} interview for application {app_row.id}",
        )
        await db.commit()
        await db.refresh(interview)
        return await self._build_response(db, interview)

    async def list_interviews(
        self, db: AsyncSession, actor: CurrentUser
    ) -> list[InterviewResponse]:
        app_ids: list[str] | None = None
        if actor.role == Role.CANDIDATE:
            cand = await self.cand_repo.get_candidate_by_user_or_email(
                db, actor.company_id, actor.user_id, actor.email
            )
            if cand is None:
                return []
            apps = await self.app_repo.list_by_company(db, actor.company_id, candidate_id=cand.id)
            app_ids = [a.id for a in apps]

        rows = await self.repo.list_by_company(db, actor.company_id, application_ids=app_ids)
        return [await self._build_response(db, r, include_turns=True) for r in rows]

    async def get_interview(
        self, db: AsyncSession, actor: CurrentUser, interview_id: str
    ) -> InterviewResponse:
        interview = await self.repo.get(db, actor.company_id, interview_id)
        if interview is None:
            raise NotFoundError("Interview not found")
        if actor.role == Role.CANDIDATE:
            app_row = await self.app_repo.get(db, actor.company_id, interview.application_id)
            cand = (
                await self.cand_repo.get_candidate(db, actor.company_id, app_row.candidate_id)
                if app_row
                else None
            )
            if cand is None or cand.user_id not in (actor.user_id, None):
                raise AppError("Forbidden interview access", status_code=403)
        return await self._build_response(db, interview, include_turns=True)

    async def start_interview(
        self, db: AsyncSession, actor: CurrentUser, interview_id: str
    ) -> InterviewResponse:
        interview = await self.repo.get(db, actor.company_id, interview_id)
        if interview is None:
            raise NotFoundError("Interview not found")

        existing_turns = await self.repo.list_turns(db, actor.company_id, interview.id)
        if existing_turns:
            return await self._build_response(db, interview, include_turns=True)

        await consume_ai_quota(db, actor.company_id, units=1)

        app_row = await self.app_repo.get(db, actor.company_id, interview.application_id)
        job = await self.job_repo.get(db, actor.company_id, app_row.job_id) if app_row else None
        cand = (
            await self.cand_repo.get_candidate(db, actor.company_id, app_row.candidate_id)
            if app_row
            else None
        )
        screening = (
            await self.app_repo.get_screening(db, actor.company_id, app_row.id) if app_row else None
        )
        resumes = (
            await self.cand_repo.list_resumes_for_candidate(db, actor.company_id, cand.id)
            if cand
            else []
        )
        resume_ctx = resumes[0].raw_text[:2000] if resumes else ""

        llm = get_llm_provider()
        bank_items = await self.job_repo.list_questions(db, actor.company_id)
        plan = await generate_interview_plan(
            llm,
            job_title=job.title if job else "Software Engineer",
            required_skills=job.required_skills if job else ["Python"],
            screening_summary=screening.summary if screening else "",
            question_bank_prompts=[b.question_text for b in bank_items],
        )

        interview.interview_plan = plan.model_dump()
        interview.status = "IN_PROGRESS"
        interview.started_at = utc_now()

        graph = build_interview_graph(llm)
        state = await graph.ainvoke(
            {
                "interview_id": interview.id,
                "company_id": actor.company_id,
                "job_title": job.title if job else "Software Engineer",
                "candidate_name": cand.full_name if cand else "Candidate",
                "resume_context": resume_ctx,
                "planned_questions": [q.model_dump() for q in plan.questions],
                "asked_questions": [],
                "transcript": [],
                "latest_candidate_message": "",
            }
        )

        interview.current_stage = state.get("current_stage", "INTRO")
        interview.asked_questions = state.get("asked_questions", [])
        await self.repo.add_turn(
            db,
            InterviewTurn(
                company_id=actor.company_id,
                interview_id=interview.id,
                turn_index=1,
                speaker="AI",
                content=state.get("ai_reply", "Welcome to your AI interview."),
                question_type=state.get("question_type", "INTRO"),
            ),
        )
        await db.commit()
        await db.refresh(interview)
        return await self._build_response(db, interview, include_turns=True)

    async def submit_turn(
        self,
        db: AsyncSession,
        actor: CurrentUser,
        interview_id: str,
        payload: InterviewTurnCreateRequest,
    ) -> InterviewTurnReplyResponse:
        interview = await self.repo.get(db, actor.company_id, interview_id)
        if interview is None:
            raise NotFoundError("Interview not found")

        turns = await self.repo.list_turns(db, actor.company_id, interview.id)
        if not turns:
            await self.start_interview(db, actor, interview_id)
            turns = await self.repo.list_turns(db, actor.company_id, interview.id)
            interview = await self.repo.get(db, actor.company_id, interview_id)
            assert interview is not None

        if interview.status == "COMPLETED":
            raise AppError("Interview has already concluded", status_code=400)

        next_idx = (turns[-1].turn_index if turns else 0) + 1
        cand_turn = await self.repo.add_turn(
            db,
            InterviewTurn(
                company_id=actor.company_id,
                interview_id=interview.id,
                turn_index=next_idx,
                speaker="CANDIDATE",
                content=payload.content.strip(),
                question_type="ANSWER",
            ),
        )

        app_row = await self.app_repo.get(db, actor.company_id, interview.application_id)
        job = await self.job_repo.get(db, actor.company_id, app_row.job_id) if app_row else None
        cand = (
            await self.cand_repo.get_candidate(db, actor.company_id, app_row.candidate_id)
            if app_row
            else None
        )

        transcript_dicts = [
            {"speaker": t.speaker, "content": t.content, "question_type": t.question_type}
            for t in [*turns, cand_turn]
        ]
        llm = get_llm_provider()
        graph = build_interview_graph(llm)
        state = await graph.ainvoke(
            {
                "interview_id": interview.id,
                "company_id": actor.company_id,
                "job_title": job.title if job else "Software Engineer",
                "candidate_name": cand.full_name if cand else "Candidate",
                "resume_context": "",
                "planned_questions": interview.interview_plan.get("questions", []),
                "asked_questions": list(interview.asked_questions),
                "transcript": transcript_dicts,
                "latest_candidate_message": payload.content.strip(),
            }
        )

        ai_turn = await self.repo.add_turn(
            db,
            InterviewTurn(
                company_id=actor.company_id,
                interview_id=interview.id,
                turn_index=next_idx + 1,
                speaker="AI",
                content=state.get("ai_reply", "Thank you."),
                question_type=state.get("question_type", "TECHNICAL"),
            ),
        )

        interview.current_stage = state.get("current_stage", interview.current_stage)
        interview.asked_questions = state.get("asked_questions", interview.asked_questions)
        if state.get("is_completed"):
            interview.status = "COMPLETED"
            interview.completed_at = utc_now()
            if app_row is not None:
                app_row.stage = "INTERVIEWED"

        await db.commit()
        await db.refresh(interview)
        await db.refresh(cand_turn)
        await db.refresh(ai_turn)
        return InterviewTurnReplyResponse(
            interview=await self._build_response(db, interview, include_turns=True),
            candidate_turn=_to_turn_response(cand_turn),
            ai_turn=_to_turn_response(ai_turn),
        )

    async def complete_interview(
        self, db: AsyncSession, actor: CurrentUser, interview_id: str
    ) -> InterviewResponse:
        interview = await self.repo.get(db, actor.company_id, interview_id)
        if interview is None:
            raise NotFoundError("Interview not found")
        interview.status = "COMPLETED"
        interview.current_stage = "CLOSING"
        interview.completed_at = utc_now()
        app_row = await self.app_repo.get(db, actor.company_id, interview.application_id)
        if app_row is not None and app_row.stage in (
            "APPLIED",
            "SHORTLISTED",
            "INTERVIEW_SCHEDULED",
        ):
            app_row.stage = "INTERVIEWED"
        await db.commit()
        await db.refresh(interview)
        return await self._build_response(db, interview, include_turns=True)

    async def export_ics(self, db: AsyncSession, actor: CurrentUser, interview_id: str) -> str:
        interview = await self.repo.get(db, actor.company_id, interview_id)
        if interview is None:
            raise NotFoundError("Interview not found")
        app_row = await self.app_repo.get(db, actor.company_id, interview.application_id)
        job = await self.job_repo.get(db, actor.company_id, app_row.job_id) if app_row else None
        return build_ics_invite(
            uid=interview.id,
            summary=f"AI Interview - {job.title if job else 'Role'}",
            description="Enterprise AI Hiring Platform adaptive technical interview.",
            start_utc=interview.scheduled_at or utc_now(),
        )
