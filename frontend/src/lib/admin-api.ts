import { api } from "./api";
import type {
  AcademicYear,
  AdminMe,
  AdminUser,
  AuditEntry,
  Country,
  Created,
  Curriculum,
  EnrollmentRow,
  StudentRow,
  TransferRequest,
  CurriculumVersion,
  Grade,
  Paged,
  SubjectRef,
  VersionTree,
} from "./admin-types";

const base = "/api/v1/admin";

export const adminApi = {
  me: () => api.get<AdminMe>(`${base}/me`),
  admins: () => api.get<Paged<AdminUser>>(`${base}/admins`),
  grant: (user_id: string, email: string) =>
    api.post<AdminUser>(`${base}/admins`, { user_id, email }),
  revoke: (user_id: string) => api.post<AdminUser>(`${base}/admins/${user_id}/revoke`),
  audit: (cursor?: string | null) =>
    api.get<Paged<AuditEntry>>(`${base}/audit-log${cursor ? `?cursor=${cursor}` : ""}`),

  // Reference data
  countries: () => api.get<Paged<Country>>(`${base}/countries`),
  createCountry: (code: string, name_ar: string) =>
    api.post<Country>(`${base}/countries`, { code, name_ar }),
  curricula: (countryId?: string) =>
    api.get<Paged<Curriculum>>(`${base}/curricula${countryId ? `?country_id=${countryId}` : ""}`),
  createCurriculum: (country_id: string, name_ar: string) =>
    api.post<Curriculum>(`${base}/curricula`, { country_id, name_ar }),
  years: () => api.get<Paged<AcademicYear>>(`${base}/academic-years`),
  createYear: (label: string, starts_on: string, ends_on: string) =>
    api.post<AcademicYear>(`${base}/academic-years`, { label, starts_on, ends_on }),
  makeCurrent: (id: string) => api.post<AcademicYear>(`${base}/academic-years/${id}/make-current`),
  grades: () => api.get<Paged<Grade>>(`${base}/grades`),
  createGrade: (label: string, sort_order: number) =>
    api.post<Grade>(`${base}/grades`, { label, sort_order }),
  subjects: () => api.get<Paged<SubjectRef>>(`${base}/subjects`),
  createSubject: (code: string, label: string) =>
    api.post<SubjectRef>(`${base}/subjects`, { code, label }),

  // Versions
  versions: (curriculumId: string) =>
    api.get<Paged<CurriculumVersion>>(`${base}/curricula/${curriculumId}/versions`),
  createVersion: (curriculumId: string, version_label: string) =>
    api.post<CurriculumVersion>(`${base}/curricula/${curriculumId}/versions`, { version_label }),
  copyVersion: (id: string, version_label: string, academic_year_id?: string) =>
    api.post<CurriculumVersion>(`${base}/curriculum-versions/${id}/copy`, {
      version_label,
      academic_year_id: academic_year_id || null,
    }),
  activate: (id: string) => api.post<CurriculumVersion>(`${base}/curriculum-versions/${id}/activate`),
  archive: (id: string) => api.post<CurriculumVersion>(`${base}/curriculum-versions/${id}/archive`),
  tree: (id: string) => api.get<VersionTree>(`${base}/curriculum-versions/${id}/tree`),

  // Structure (draft only)
  addOffering: (versionId: string, academic_year_id: string, grade_id: string) =>
    api.post<Created>(`${base}/curriculum-versions/${versionId}/offerings`, {
      academic_year_id,
      grade_id,
    }),
  addTerm: (offeringId: string, body: { label_ar: string; sequence: number; starts_on: string; ends_on: string }) =>
    api.post<Created>(`${base}/offerings/${offeringId}/terms`, body),
  addSubject: (termId: string, subject_id: string, sequence: number) =>
    api.post<Created>(`${base}/offering-terms/${termId}/subjects`, { subject_id, sequence }),
  addUnit: (linkId: string, title_ar: string, sequence: number) =>
    api.post<Created>(`${base}/offering-subjects/${linkId}/units`, { title_ar, sequence }),
  addLesson: (unitId: string, title: string, slug: string, sequence: number) =>
    api.post<Created>(`${base}/units/${unitId}/lessons`, { title, slug, sequence }),
  deleteLesson: (id: string) => api.del<void>(`${base}/lessons/${id}`),
  deleteUnit: (id: string) => api.del<void>(`${base}/units/${id}`),
  lessonOrder: (unitId: string, lesson_ids: string[]) =>
    api.put<void>(`${base}/units/${unitId}/lesson-order`, { lesson_ids }),
  unitOrder: (linkId: string, unit_ids: string[]) =>
    api.put<void>(`${base}/offering-subjects/${linkId}/unit-order`, { unit_ids }),
  addPrerequisite: (lessonId: string, prerequisite_lesson_id: string, kind: string) =>
    api.post<Created>(`${base}/lessons/${lessonId}/prerequisites`, { prerequisite_lesson_id, kind }),
  removePrerequisite: (id: string) => api.del<void>(`${base}/lesson-prerequisites/${id}`),

  // Students and enrollments
  students: (q: string) => api.get<Paged<StudentRow>>(`${base}/students?q=${encodeURIComponent(q)}`),
  studentEnrollments: (studentId: string) =>
    api.get<Paged<EnrollmentRow>>(`${base}/students/${studentId}/enrollments`),
  enroll: (student_id: string, offering_id: string, active_offering_term_id: string) =>
    api.post<EnrollmentRow>(`${base}/enrollments`, { student_id, offering_id, active_offering_term_id }),
  enrollmentAction: (id: string, action: "suspend" | "reactivate" | "close", reason: string) =>
    api.post<EnrollmentRow>(`${base}/enrollments/${id}/${action}`, { reason: reason || null }),
  changeTerm: (id: string, offering_term_id: string, reason: string) =>
    api.post<EnrollmentRow>(`${base}/enrollments/${id}/change-term`, { offering_term_id, reason }),

  // Transfers (four-eyes)
  transfers: (status?: string) =>
    api.get<Paged<TransferRequest>>(`${base}/transfer-requests${status ? `?status=${status}` : ""}`),
  submitTransfer: (source_enrollment_id: string, target_curriculum_version_id: string, reason: string) =>
    api.post<TransferRequest>(`${base}/transfer-requests`, {
      source_enrollment_id,
      target_curriculum_version_id,
      reason,
    }),
  approveTransfer: (id: string, target_offering_term_id: string, decision_reason: string) =>
    api.post<unknown>(`${base}/transfer-requests/${id}/approve`, {
      target_offering_term_id,
      decision_reason: decision_reason || null,
    }),
  rejectTransfer: (id: string, decision_reason: string) =>
    api.post<TransferRequest>(`${base}/transfer-requests/${id}/reject`, { decision_reason }),
};

export const ENROLLMENT_STATUS_LABEL: Record<string, { text: string; tone: string }> = {
  active: { text: "نشط", tone: "badge-sourced" },
  suspended: { text: "موقوف مؤقتًا", tone: "badge-generated" },
  closed: { text: "مغلق", tone: "badge-declined" },
  transferred: { text: "منقول", tone: "badge-declined" },
};

export const HISTORY_ACTION_LABEL: Record<string, string> = {
  created: "تسجيل جديد",
  suspended: "إيقاف مؤقت",
  reactivated: "إعادة تفعيل",
  closed: "إغلاق",
  term_changed: "تغيير الفصل الدراسي",
  transferred_out: "نقل إلى منهج آخر",
  transferred_in: "قادم من منهج آخر",
  migrated: "ترحيل من النظام القديم",
};

export const VERSION_STATUS_LABEL: Record<string, { text: string; tone: string }> = {
  draft: { text: "مسودة", tone: "badge-generated" },
  active: { text: "مفعّلة", tone: "badge-sourced" },
  archived: { text: "مؤرشفة", tone: "badge-declined" },
};

/** Arabic labels for audit actions shown in the admin UI. */
export function auditActionLabel(action: string): string {
  const labels: Record<string, string> = {
    "admin.bootstrap": "إنشاء أول مسؤول",
    "admin.grant": "منح صلاحية مسؤول",
    "admin.revoke": "سحب صلاحية مسؤول",
    "country.create": "إضافة دولة",
    "curriculum.create": "إضافة منهج",
    "academic_year.create": "إضافة عام دراسي",
    "academic_year.make_current": "تعيين العام الحالي",
    "grade.create": "إضافة صف",
    "subject.create": "إضافة مادة",
    "curriculum_version.create": "إنشاء نسخة منهج",
    "curriculum_version.copy": "نسخ نسخة منهج",
    "curriculum_version.activate": "تفعيل نسخة منهج",
    "curriculum_version.archive": "أرشفة نسخة منهج",
    "offering.create": "إضافة عرض دراسي",
    "offering_term.create": "إضافة فصل دراسي",
    "offering_subject.create": "ربط مادة بفصل",
    "unit.create": "إضافة وحدة",
    "lesson.create": "إضافة درس",
    "lesson.reorder": "إعادة ترتيب الدروس",
    "lesson_prerequisite.create": "إضافة متطلب سابق",
    "enrollment.created": "تسجيل طالب",
    "enrollment.suspended": "إيقاف تسجيل مؤقتًا",
    "enrollment.reactivated": "إعادة تفعيل تسجيل",
    "enrollment.closed": "إغلاق تسجيل",
    "enrollment.term_changed": "تغيير فصل الطالب",
    "transfer.submit": "طلب نقل طالب",
    "transfer.approve": "الموافقة على نقل",
    "transfer.reject": "رفض طلب نقل",
  };
  return labels[action] ?? action;
}
