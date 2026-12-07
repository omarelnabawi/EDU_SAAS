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
    ) -> None:
        super().__init__(message or code)
        self.status_code = status_code
        self.code = code
        self.message = message or code
        self.retry_after = retry_after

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
    def __init__(self, code: str, message: str = "تعارض في الحالة.") -> None:
        super().__init__(409, code, message)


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
