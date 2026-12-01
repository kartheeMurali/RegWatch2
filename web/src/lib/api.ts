export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface UserInfo {
  email: string;
  name: string;
  role: "OFFICER" | "ANALYST" | string;
}

export interface DashboardMetrics {
  total_documents: number;
  total_clauses: number;
  total_obligations: number;
  pending_reviews: number;
  approved_findings: number;
  rejected_findings: number;
  overdue_count: number;
  upcoming_due_7d: number;
  upcoming_due_30d: number;
  by_severity: Record<string, number>;
  by_coverage: Record<string, number>;
  by_regulator: Record<string, number>;
}

export interface CircularSummary {
  id: number;
  regulator: string;
  circular_no: string;
  title: string;
  issue_date: string | null;
  effective_date: string | null;
  source_path: string;
  clauses_count: number;
  obligations_count: number;
}

export interface ClauseItem {
  id: number;
  doc_id: number;
  clause_ref: string;
  page_no: number;
  text: string;
}

export interface CircularDetail extends CircularSummary {
  clauses: ClauseItem[];
}

export interface ObligationItem {
  id: number;
  clause_id: number;
  doc_id: number;
  regulator: string;
  circular_no: string;
  clause_ref: string;
  page_no: number;
  what: string;
  who: string;
  by_when: string | null;
  obligation_type: string;
  recurrence: string | null;
  verbatim_quote: string;
  confidence: number;
  status: string;
  ambiguity_flags: string[];
  confidence_breakdown: Record<string, number>;
  summary: string | null;
  coverage_status: string | null;
  severity_band: string | null;
  severity_score: number | null;
  due_date: string | null;
  owner: string | null;
  policy_code: string | null;
  control_code: string | null;
}

export interface ActionItem {
  id: number;
  gap_id: number;
  title: string;
  owner: string;
  due_date: string;
  acceptance_criteria: string;
  external_ticket_id: string | null;
  status: string;
}

export interface ReviewQueueItem {
  finding_id: number;
  obligation_id: number;
  doc_id: number;
  regulator: string;
  circular_no: string;
  circular_title: string;
  clause_ref: string;
  page_no: number;
  verbatim_quote: string;
  what: string;
  who: string;
  by_when: string | null;
  obligation_type: string;
  recurrence: string | null;
  confidence: number;
  confidence_breakdown: Record<string, number>;
  ambiguity_flags: string[];
  summary: string | null;
  coverage_status: string;
  reasoning: string;
  retrieval_score: number;
  policy_code: string | null;
  policy_title: string | null;
  policy_text: string | null;
  control_code: string | null;
  control_description: string | null;
  control_system: string | null;
  control_owner: string | null;
  severity_score: number;
  severity_band: string;
  due_date: string;
  status: string;
  policy_redline: string | null;
  review_reason: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  action_items: ActionItem[];
}

export interface LibraryDocument {
  id: number;
  regulator: string;
  circular_no: string;
  title: string;
  issue_date: string | null;
  effective_date: string | null;
  source_path: string;
  kind: "company" | "regulatory" | string;
  clauses_count: number;
  obligations_count: number;
  in_scope: boolean;
}

export interface AuditEntry {
  id: number;
  entity_type: string;
  entity_id: number;
  actor: string;
  action: string;
  before_json: Record<string, unknown> | null;
  after_json: Record<string, unknown> | null;
  reason: string | null;
  ts: string;
}

export interface AuditPage {
  items: AuditEntry[];
  total: number;
  page: number;
  page_size: number;
}

export interface AssistantCitation {
  kind: string;
  code: string;
  title: string;
  owner: string;
  excerpt: string;
  score: number;
}

export interface AssistantResponse {
  answer: string;
  citations: AssistantCitation[];
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("regwatch_token");
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      detail = data.detail || data.error || detail;
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}
