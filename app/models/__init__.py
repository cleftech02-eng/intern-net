"""Import every model so SQLAlchemy metadata is complete for Alembic."""

from app.models.agent import Agent, AgentMemory, ManagerDecision
from app.models.auth_security import Invitation, LoginAttempt, RateLimitCounter
from app.models.career_track import CareerTrack
from app.models.internship import (
    InternshipCycle,
    InternshipTask,
    InviteCode,
    ReliabilityEvent,
    TaskAttempt,
    Tool,
    VerificationCode,
)
from app.models.message import Message
from app.models.notification import Notification
from app.models.organisation import Department, Organisation
from app.models.performance import Appeal, PerformanceRecord
from app.models.placement import Application, Company, Opportunity
from app.models.portfolio import PortfolioEntry, VerificationRecord
from app.models.programme import Programme
from app.models.project import Project
from app.models.submission import Review, Submission
from app.models.task import Task, TaskComment, TaskDependency
from app.models.team import Team, TeamMember
from app.models.user import User
from app.models.workplace_event import ActivityLog, WorkplaceEvent

__all__ = [
    "Agent",
    "AgentMemory",
    "Appeal",
    "Application",
    "ActivityLog",
    "CareerTrack",
    "Company",
    "InternshipCycle",
    "Invitation",
    "InternshipTask",
    "InviteCode",
    "LoginAttempt",
    "RateLimitCounter",
    "ReliabilityEvent",
    "TaskAttempt",
    "Tool",
    "VerificationCode",
    "Department",
    "ManagerDecision",
    "Message",
    "Notification",
    "Opportunity",
    "Organisation",
    "PerformanceRecord",
    "PortfolioEntry",
    "Programme",
    "Project",
    "Review",
    "Submission",
    "Task",
    "TaskComment",
    "TaskDependency",
    "Team",
    "TeamMember",
    "User",
    "VerificationRecord",
    "WorkplaceEvent",
]
