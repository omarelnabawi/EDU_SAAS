// Shapes of the admin API (specs/002-academic-administration/contracts/api.md).

export interface AdminMe {
  user_id: string;
  email: string;
  is_admin: boolean;
}

export interface AdminUser {
  user_id: string;
  email: string;
  granted_by: string | null;
  granted_at: string;
  revoked_by: string | null;
  revoked_at: string | null;
  is_active: boolean;
}

export interface Paged<T> {
  items: T[];
  next_cursor: string | null;
}

export interface AuditEntry {
  id: string;
  actor_user_id: string;
  action: string;
  entity_type: string;
  entity_id: string;
  changes: Record<string, unknown>;
  created_at: string;
}

export interface Country {
  id: string;
  code: string;
  name_ar: string;
  is_archived: boolean;
}

export interface Curriculum {
  id: string;
  country_id: string;
  name_ar: string;
  is_archived: boolean;
}

export interface AcademicYear {
  id: string;
  label: string;
  starts_on: string;
  ends_on: string;
  is_current: boolean;
}

export interface Grade {
  id: string;
  label: string;
  stage: string;
  sort_order: number;
}

export interface SubjectRef {
  id: string;
  code: string | null;
  label: string;
}

export type VersionStatus = "draft" | "active" | "archived";

export interface CurriculumVersion {
  id: string;
  curriculum_id: string;
  version_label: string;
  status: VersionStatus;
  copied_from_version_id: string | null;
  activated_at: string | null;
  archived_at: string | null;
}

export interface TreeLesson {
  id: string;
  title: string;
  slug: string;
  sequence: number;
}

export interface TreeUnit {
  id: string;
  title_ar: string;
  sequence: number;
  lessons: TreeLesson[];
}

export interface TreeSubject {
  id: string;
  subject_id: string;
  label: string;
  sequence: number;
  units: TreeUnit[];
}

export interface TreeTerm {
  id: string;
  label_ar: string;
  sequence: number;
  starts_on: string;
  ends_on: string;
  subjects: TreeSubject[];
}

export interface TreeOffering {
  id: string;
  academic_year_id: string;
  academic_year_label: string;
  grade_id: string;
  grade_label: string;
  terms: TreeTerm[];
}

export interface VersionTree {
  version: {
    id: string;
    curriculum_id: string;
    version_label: string;
    status: VersionStatus;
    copied_from_version_id: string | null;
  };
  offerings: TreeOffering[];
  prerequisites: { id: string; lesson_id: string; prerequisite_lesson_id: string; kind: string }[];
}

export interface Created {
  id: string;
}

export interface StudentRow {
  id: string;
  email: string | null;
  display_name: string | null;
  status: string;
}

export interface HistoryEntry {
  id: string;
  action: string;
  from_status: string | null;
  to_status: string | null;
  from_offering_term_id: string | null;
  to_offering_term_id: string | null;
  actor_user_id: string;
  reason: string | null;
  transfer_request_id: string | null;
  created_at: string;
}

export interface EnrollmentRow {
  id: string;
  student_id: string;
  academic_year_id: string;
  offering_id: string;
  active_offering_term_id: string;
  status: "active" | "suspended" | "closed" | "transferred";
  closed_at: string | null;
  created_at: string;
  academic_year_label: string | null;
  grade_label: string | null;
  version_label: string | null;
  curriculum_version_id: string | null;
  term_label: string | null;
  history: HistoryEntry[] | null;
}

export interface TransferRequest {
  id: string;
  source_enrollment_id: string;
  target_curriculum_version_id: string;
  target_offering_id: string | null;
  target_offering_term_id: string | null;
  status: "pending" | "approved" | "rejected";
  submitted_by: string;
  decided_by: string | null;
  reason: string;
  decision_reason: string | null;
  decided_at: string | null;
  target_enrollment_id: string | null;
  created_at: string;
}
