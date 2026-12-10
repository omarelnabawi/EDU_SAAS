"""Single registry so Alembic and the app see every model."""

from __future__ import annotations

from app.core.base import Base
from app.modules.admin.models import AdminAuditLog, AdminUser
from app.modules.conversations.models import (
    Conversation,
    ConversationSession,
    LearningProfile,
    Message,
    RollingSummary,
)
from app.modules.curriculum.models import (
    AcademicOffering,
    AcademicYear,
    Country,
    Curriculum,
    CurriculumVersion,
    Grade,
    Lesson,
    LessonPrerequisite,
    LessonVersion,
    OfferingSubject,
    OfferingTerm,
    SourceDocument,
    Subject,
    Term,
    Unit,
)
from app.modules.enrollment.models import Enrollment, EnrollmentHistory, TransferRequest
from app.modules.identity.models import Student

__all__ = [
    "Base",
    "Student",
    "Enrollment",
    "AcademicYear",
    "Grade",
    "Term",
    "CurriculumVersion",
    "Subject",
    "SourceDocument",
    "Lesson",
    "LessonVersion",
    "Conversation",
    "Message",
    "RollingSummary",
    "ConversationSession",
    "LearningProfile",
    "AdminUser",
    "AdminAuditLog",
    "Country",
    "Curriculum",
    "AcademicOffering",
    "OfferingTerm",
    "OfferingSubject",
    "Unit",
    "LessonPrerequisite",
    "EnrollmentHistory",
    "TransferRequest",
]
