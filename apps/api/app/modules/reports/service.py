"""Explainable AI scorecard generation, HR human override, and analytics service."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.factory import get_llm_provider
from app.ai.pipelines.hiring_pipelines import analyze_communication, generate_final_report
from app.core.exceptions import NotFoundError
from app.core.security import CurrentUser
from app.modules.applications.repository import ApplicationRepository
from app.modules.assessments.repository import AssessmentRepository
from app.modules.candidates.repository import CandidateRepository
from app.modules.companies.repository import consume_ai_quota, record_audit_event
from app.modules.interviews.repository import InterviewRepository
from app.modules.jobs.repository import JobRepository
from app.modules.reports.models import InterviewReport
from app.modules.reports.repository import ReportRepository
from app.modules.reports.schemas import (
    AnalyticsSummaryResponse,
    InterviewReportResponse,
    ReportOverrideRequest,
)


class ReportService:
    """Compiles explainable scorecards with human-in-the-loop override & analytics."""

    def __init__(self, repo: ReportRepository | None = None) -> None:
        self.repo = repo or ReportRepository()
        self.interview_repo = InterviewRepository()
        self.app_repo = ApplicationRepository()
        self.job_repo = JobRepository()
        self.cand_repo = CandidateRepository()
        self.assessment_repo = AssessmentRepository()

    async def _enrich_report(self, db: AsyncSession, r: InterviewReport) -> InterviewReportResponse:
        interview = await self.interview_repo.get(db, r.company_id, r.interview_id)
        app_row = (
            await self.app_repo.get(db, r.company_id, interview.application_id)
            if interview
            else None
        )
        job = await self.job_repo.get(db, r.company_id, app_row.job_id) if app_row else None
        cand = (
            await self.cand_repo.get_candidate(db, r.company_id, app_row.candidate_id)
            if app_row
            else None
        )
        return InterviewReportResponse(
            id=r.id,
            company_id=r.company_id,
            interview_id=r.interview_id,
            overall_score=r.overall_score,
            hiring_recommendation=r.hiring_recommendation,
            technical_score=r.technical_score,
            communication_score=r.communication_score,
            coding_score=r.coding_score,
            executive_summary=r.executive_summary,
            rubric_breakdown=r.rubric_breakdown,
            communication_analysis=r.communication_analysis,
            evidence_highlights=r.evidence_highlights,
            risks_and_gaps=r.risks_and_gaps,
            human_overridden=r.human_overridden,
            override_recommendation=r.override_recommendation,
            override_by_user_id=r.override_by_user_id,
            hr_notes=r.hr_notes,
            candidate_name=cand.full_name if cand else "",
            job_title=job.title if job else "",
            created_at=r.created_at,
            updated_at=r.updated_at,
        )

    async def generate_report_for_interview(
        self, db: AsyncSession, actor: CurrentUser, interview_id: str
    ) -> InterviewReportResponse:
        interview = await self.interview_repo.get(db, actor.company_id, interview_id)
        if interview is None:
            raise NotFoundError("Interview not found")

        await consume_ai_quota(db, actor.company_id, units=1)

        app_row = await self.app_repo.get(db, actor.company_id, interview.application_id)
        job = await self.job_repo.get(db, actor.company_id, app_row.job_id) if app_row else None
        screening = (
            await self.app_repo.get_screening(db, actor.company_id, app_row.id) if app_row else None
        )
        turns = await self.interview_repo.list_turns(db, actor.company_id, interview.id)
        submissions = await self.assessment_repo.list_submissions(
            db, actor.company_id, interview_id=interview.id
        )

        transcript_text = "\n".join(f"{t.speaker}: {t.content}" for t in turns)
        llm = get_llm_provider()
        comm = await analyze_communication(llm, transcript_text=transcript_text)

        coding_summary = "No coding submission recorded."
        if submissions:
            latest_sub = submissions[0]
            coding_summary = (
                f"Language={latest_sub.language}, Tests={latest_sub.passed_tests}/{latest_sub.total_tests}, "
                f"Review={latest_sub.ai_review}"
            )

        final = await generate_final_report(
            llm,
            job_title=job.title if job else "Software Engineer",
            screening_summary=screening.summary if screening else "Not screened",
            communication_summary=comm.model_dump_json(),
            coding_summary=coding_summary,
            transcript_excerpt=transcript_text,
        )

        rubric = (
            job.rubric
            if job
            else {"technical_weight": 0.5, "communication_weight": 0.25, "coding_weight": 0.25}
        )
        existing = await self.repo.get_by_interview(db, actor.company_id, interview.id)
        if existing is None:
            report = InterviewReport(
                company_id=actor.company_id,
                interview_id=interview.id,
                overall_score=final.overall_score,
                hiring_recommendation=final.hiring_recommendation,
                technical_score=final.technical_score,
                communication_score=final.communication_score,
                coding_score=final.coding_score,
                executive_summary=final.executive_summary,
                rubric_breakdown=rubric,
                communication_analysis=comm.model_dump(),
                evidence_highlights=final.evidence_highlights,
                risks_and_gaps=final.risks_and_gaps,
            )
            await self.repo.save(db, report)
        else:
            existing.overall_score = final.overall_score
            existing.hiring_recommendation = final.hiring_recommendation
            existing.technical_score = final.technical_score
            existing.communication_score = final.communication_score
            existing.coding_score = final.coding_score
            existing.executive_summary = final.executive_summary
            existing.rubric_breakdown = rubric
            existing.communication_analysis = comm.model_dump()
            existing.evidence_highlights = final.evidence_highlights
            existing.risks_and_gaps = final.risks_and_gaps
            report = existing

        await record_audit_event(
            db,
            company_id=actor.company_id,
            actor_user_id=actor.user_id,
            action="INTERVIEW_REPORT_GENERATED",
            resource_type="interview_report",
            resource_id=report.id,
            details={"overall_score": report.overall_score, "rec": report.hiring_recommendation},
            summary=f"Generated explainable report for interview {interview.id}",
        )
        await db.commit()
        await db.refresh(report)
        return await self._enrich_report(db, report)

    async def list_reports(
        self, db: AsyncSession, company_id: str
    ) -> list[InterviewReportResponse]:
        reports = await self.repo.list_reports(db, company_id)
        return [await self._enrich_report(db, r) for r in reports]

    async def override_report(
        self,
        db: AsyncSession,
        actor: CurrentUser,
        report_id: str,
        payload: ReportOverrideRequest,
    ) -> InterviewReportResponse:
        report = await self.repo.get_by_id(db, actor.company_id, report_id)
        if report is None:
            raise NotFoundError("Interview report not found")

        report.human_overridden = True
        report.override_recommendation = payload.override_recommendation
        report.override_by_user_id = actor.user_id
        report.hr_notes = payload.hr_notes.strip()

        await record_audit_event(
            db,
            company_id=actor.company_id,
            actor_user_id=actor.user_id,
            action="HR_REPORT_OVERRIDDEN",
            resource_type="interview_report",
            resource_id=report.id,
            details={
                "ai_recommendation": report.hiring_recommendation,
                "override_recommendation": payload.override_recommendation,
            },
            summary=f"HR overrode AI recommendation to {payload.override_recommendation}",
        )
        await db.commit()
        await db.refresh(report)
        return await self._enrich_report(db, report)

    async def get_analytics(self, db: AsyncSession, company_id: str) -> AnalyticsSummaryResponse:
        counts = await self.repo.get_analytics_counts(db, company_id)
        return AnalyticsSummaryResponse(**counts)
