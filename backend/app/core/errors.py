"""Uniform API error envelope (see contracts/api.md)."""

from __future__ import annotations

from http import HTTPStatus


class ApiError(Exception):
    """Domain error carrying a stable machine-readable code."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str = "",
        *,
        retry_after: int | None = None,
        details: dict | None = None,
    ) -> None:
        super().__init__(message or code)
        self.status_code = status_code
        self.code = code
        self.message = message or code
        self.retry_after = retry_after
        self.details = details

    @property
    def reason(self) -> str:
        try:
            return HTTPStatus(self.status_code).phrase
        except ValueError:  # pragma: no cover
            return "Error"


class Unauthorized(ApiError):
    def __init__(self, message: str = "المصادقة مطلوبة.") -> None:
        super().__init__(401, "unauthorized", message)


class Forbidden(ApiError):
    def __init__(self, code: str = "forbidden", message: str = "غير مسموح.") -> None:
        super().__init__(403, code, message)


class NotFound(ApiError):
    def __init__(self, code: str, message: str = "العنصر غير موجود.") -> None:
        super().__init__(404, code, message)


class Conflict(ApiError):
    def __init__(
        self, code: str, message: str = "تعارض في الحالة.", *, details: dict | None = None
    ) -> None:
        super().__init__(409, code, message, details=details)


class BadRequest(ApiError):
    def __init__(self, code: str, message: str = "طلب غير صالح.") -> None:
        super().__init__(400, code, message)


def no_eligible_enrollment() -> ApiError:
    return NotFound(
        "no_eligible_enrollment",
        "لا يوجد تسجيل دراسي ساري لهذا العام. راجع شؤون الطلاب.",
    )


def out_of_academic_context() -> ApiError:
    return Forbidden("out_of_academic_context", "هذا الدرس خارج نطاقك الدراسي.")


def lesson_not_found() -> ApiError:
    return NotFound("lesson_not_found", "الدرس غير متاح.")


def conversation_not_found() -> ApiError:
    return NotFound("conversation_not_found", "المحادثة غير موجودة.")


def not_conversation_owner() -> ApiError:
    return Forbidden("not_conversation_owner", "هذه المحادثة لطالب آخر.")


def session_expired() -> ApiError:
    return Conflict("session_expired", "انتهت الجلسة بسبب عدم النشاط. أعد فتح المحادثة.")


def message_too_large() -> ApiError:
    return ApiError(413, "message_too_large", "الرسالة أطول من الحد المسموح.")


def rate_limited(retry_after: int = 30) -> ApiError:
    return ApiError(429, "rate_limited", "محاولات كثيرة. انتظر قليلًا.", retry_after=retry_after)


# --- 002 admin error codes (contracts/api.md §Common error codes) -------------


def admin_required() -> ApiError:
    return Forbidden("admin_required", "هذه الصفحة للمسؤولين فقط.")


def admin_not_found() -> ApiError:
    return NotFound("not_found", "العنصر غير موجود.")


def version_not_draft() -> ApiError:
    return Conflict("version_not_draft", "لا يمكن تعديل هيكل نسخة منهج غير مسودة.")


def invalid_version_transition() -> ApiError:
    return Conflict("invalid_version_transition", "هذا التغيير في حالة النسخة غير مسموح.")


def duplicate(message: str = "يوجد عنصر بنفس البيانات بالفعل.") -> ApiError:
    return Conflict("duplicate", message)


def has_dependants() -> ApiError:
    return Conflict("has_dependants", "لا يمكن الحذف أو الأرشفة لوجود عناصر مرتبطة.")


def enrollment_conflict() -> ApiError:
    return Conflict("enrollment_conflict", "يوجد تسجيل مفتوح آخر لهذا الطالب في نفس العام.")


def last_admin() -> ApiError:
    return Conflict("last_admin", "لا يمكن سحب صلاحية آخر مسؤول نشط.")


def four_eyes_violation() -> ApiError:
    return Forbidden("four_eyes_violation", "لا يمكن لمقدّم الطلب الموافقة عليه بنفسه.")


def unprocessable(code: str, message: str) -> ApiError:
    return ApiError(422, code, message)


# Named database constraints -> contract error (one place, T011).
_CONSTRAINT_ERRORS = {
    "uq_one_open_enrollment_per_student_year": enrollment_conflict,
    "uq_enrollment_student_year": enrollment_conflict,
    "ck_transfer_four_eyes": four_eyes_violation,
}


def from_integrity_error(exc: Exception) -> ApiError:
    """Map an IntegrityError on a named constraint to its contract error code."""
    text = str(getattr(exc, "orig", exc))
    for name, factory in _CONSTRAINT_ERRORS.items():
        if name in text:
            return factory()
    if "UNIQUE" in text.upper() or "duplicate key" in text:
        if "enrollments.student_id, enrollments.academic_year_id" in text:
            return enrollment_conflict()
        return duplicate()
    return Conflict("integrity_error", "تعذّر حفظ التغيير بسبب تعارض في البيانات.")
