"""Domain modules registry ensuring all SQLAlchemy ORM models are registered on Base.metadata."""

from app.modules.applications.models import Application, ScreeningResult
from app.modules.assessments.models import CodingChallenge, CodingSubmission
from app.modules.auth.models import User
from app.modules.candidates.models import Candidate, DocumentChunk, Resume
from app.modules.companies.models import AuditLog, Company
from app.modules.interviews.models import Interview, InterviewTurn
from app.modules.jobs.models import Job, QuestionBankItem
from app.modules.notifications.models import BackgroundJob, NotificationLog
from app.modules.reports.models import InterviewReport

__all__ = [
    "Application",
    "AuditLog",
    "BackgroundJob",
    "Candidate",
    "CodingChallenge",
    "CodingSubmission",
    "Company",
    "DocumentChunk",
    "Interview",
    "InterviewReport",
    "InterviewTurn",
    "Job",
    "NotificationLog",
    "QuestionBankItem",
    "Resume",
    "ScreeningResult",
    "User",
]
