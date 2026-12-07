"""Single registry so Alembic and the app see every model."""

from __future__ import annotations

from app.core.base import Base
from app.modules.conversations.models import (
    Conversation,
    ConversationSession,
    LearningProfile,
    Message,
    RollingSummary,
)
from app.modules.curriculum.models import (
    AcademicYear,
    CurriculumVersion,
    Grade,
    Lesson,
    LessonVersion,
    SourceDocument,
    Subject,
    Term,
)
from app.modules.identity.models import Enrollment, Student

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
]
