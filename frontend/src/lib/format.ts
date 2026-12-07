/** Arabic UI copy for API error codes. Rendering from the code keeps the
 *  interface consistent even if the backend message changes. */
const MESSAGES: Record<string, string> = {
  unauthorized: "انتهت صلاحية الدخول. سجّل الدخول من جديد.",
  no_eligible_enrollment: "لا يوجد تسجيل دراسي ساري لهذا العام. راجع شؤون الطلاب.",
  out_of_academic_context: "هذا الدرس خارج نطاقك الدراسي.",
  lesson_not_found: "هذا الدرس غير متاح أو لم يُنشر بعد.",
  conversation_not_found: "المحادثة غير موجودة.",
  not_conversation_owner: "هذه المحادثة لا تخص حسابك.",
  session_expired: "انتهت الجلسة لعدم النشاط، ونبدأ جلسة جديدة.",
  message_too_large: "الرسالة أطول من الحد المسموح (2000 حرف).",
  rate_limited: "أرسلت رسائل كثيرة بسرعة. انتظر قليلًا ثم حاول مرة أخرى.",
  empty_message: "اكتب سؤالك أولًا.",
  tutor_unavailable: "تعذّر الحصول على رد الآن. أعد المحاولة.",
  context_selection_required: "لديك أكثر من تسجيل دراسي. اختر التسجيل المطلوب.",
  invalid_context_selection: "التسجيل المختار غير صالح.",
  validation_error: "البيانات المرسلة غير صالحة.",
  forbidden: "غير مسموح بهذا الإجراء.",
};

export function messageForCode(code: string, fallback?: string): string {
  return MESSAGES[code] ?? fallback ?? "حدث خطأ غير متوقع. حاول مرة أخرى.";
}

export function groundingLabel(grounding?: string | null): { text: string; tone: string } | null {
  switch (grounding) {
    case "sourced":
      return { text: "معلومات من الدرس", tone: "badge-sourced" };
    case "generated":
      return { text: "شرح مُعاد صياغته", tone: "badge-generated" };
    case "declined_redirect":
      return { text: "خارج نطاق الدرس", tone: "badge-declined" };
    case "fictional_labelled":
      return { text: "مثال توضيحي", tone: "badge-generated" };
    default:
      return null;
  }
}

export function formatArabicDate(value?: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("ar-EG", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}
