export type Grounding = "sourced" | "generated" | "declined_redirect" | "fictional_labelled";

export interface AcademicContext {
  academic_year_id: string;
  curriculum_version_id: string | null;
  grade_id: string;
  term_id: string;
  subject_id: string | null;
  subject_ids: string[];
}

export interface ContextResponse {
  student_id: string;
  academic_context: AcademicContext | null;
  enrollment_status: string | null;
  context_selection_required: boolean;
}

export interface LessonSummary {
  lesson_id: string;
  title: string;
  subject_label: string;
  lesson_version_id: string;
  version_number: number;
  published_at: string | null;
}

export interface LessonDetail extends LessonSummary {
  content: string;
  academic_context: Record<string, unknown>;
}

export interface ConversationSummary {
  conversation_id: string;
  lesson_version_id: string;
  status: "open" | "ended";
  exchange_count: number;
  started_at: string;
  last_activity_at: string;
}

export interface ChatMessage {
  sequence: number;
  role: "student" | "tutor";
  content: string;
  grounding?: Grounding | null;
}

export interface ResumePayload {
  conversation_id: string;
  lesson: {
    lesson_id: string;
    title: string;
    lesson_version_id: string;
    version_number: number;
  };
  academic_context_snapshot: Record<string, unknown>;
  rolling_summary: { text: string; covered_through_sequence: number } | null;
  recent_messages: ChatMessage[];
  session: { active: boolean; expires_at: string | null };
}

export interface SendMessageResponse {
  student_message: ChatMessage;
  tutor_message: ChatMessage;
  exchange_count: number;
  summary_refreshed: boolean;
}

export interface ApiErrorBody {
  error: { code: string; message: string };
}
