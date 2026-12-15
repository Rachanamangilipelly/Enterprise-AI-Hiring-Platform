"""Tenant-scoped repository for InterviewReports and company analytics."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.applications.models import Application
from app.modules.candidates.models import Candidate
from app.modules.interviews.models import Interview
from app.modules.jobs.models import Job
from app.modules.reports.models import InterviewReport


class ReportRepository:
    """Data access strictly scoped by company_id."""

    async def get_by_interview(
        self, db: AsyncSession, company_id: str, interview_id: str
    ) -> InterviewReport | None:
        stmt = select(InterviewReport).where(
            InterviewReport.company_id == company_id,
            InterviewReport.interview_id == interview_id,
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def get_by_id(
        self, db: AsyncSession, company_id: str, report_id: str
    ) -> InterviewReport | None:
        stmt = select(InterviewReport).where(
            InterviewReport.company_id == company_id,
            InterviewReport.id == report_id,
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def list_reports(self, db: AsyncSession, company_id: str) -> list[InterviewReport]:
        stmt = (
            select(InterviewReport)
            .where(InterviewReport.company_id == company_id)
            .order_by(InterviewReport.created_at.desc())
        )
        return list((await db.execute(stmt)).scalars().all())

    async def save(self, db: AsyncSession, report: InterviewReport) -> InterviewReport:
        db.add(report)
        await db.flush()
        return report

    async def get_analytics_counts(self, db: AsyncSession, company_id: str) -> dict:
        jobs = (await db.execute(select(Job).where(Job.company_id == company_id))).scalars().all()
        cand_count = int(
            (
                await db.execute(
                    select(func.count(Candidate.id)).where(Candidate.company_id == company_id)
                )
            ).scalar_one()
            or 0
        )
        apps = (
            (await db.execute(select(Application).where(Application.company_id == company_id)))
            .scalars()
            .all()
        )
        interviews = (
            (await db.execute(select(Interview).where(Interview.company_id == company_id)))
            .scalars()
            .all()
        )
        reports = await self.list_reports(db, company_id)

        stage_breakdown: dict[str, int] = {}
        for a in apps:
            stage_breakdown[a.stage] = stage_breakdown.get(a.stage, 0) + 1

        avg_score = (
            round(sum(r.overall_score for r in reports) / len(reports), 1) if reports else 0.0
        )
        return {
            "total_jobs": len(jobs),
            "open_jobs": sum(1 for j in jobs if j.status == "OPEN"),
            "total_candidates": cand_count,
            "total_applications": len(apps),
            "shortlisted_applications": sum(1 for a in apps if a.stage == "SHORTLISTED"),
            "total_interviews": len(interviews),
            "completed_interviews": sum(1 for i in interviews if i.status == "COMPLETED"),
            "total_reports": len(reports),
            "avg_overall_score": avg_score,
            "stage_breakdown": stage_breakdown,
        }
