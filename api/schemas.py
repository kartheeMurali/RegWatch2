"""Pydantic request and response schemas for RegWatch API."""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class PipelineRunRequest(BaseModel):
    doc_ids: Optional[List[int]] = None
    use_samples: bool = True
    use_scope: bool = False
    single_doc_filename: Optional[str] = None


class PipelineRunResponse(BaseModel):
    status: str
    documents_processed: int
    clauses_indexed: int
    obligations_extracted: int
    mappings_created: int
    gaps_queued: int
    coverage_breakdown: Dict[str, int]


class ClauseOut(BaseModel):
    id: int
    doc_id: int
    clause_ref: str
    page_no: int
    text: str


class CircularSummaryOut(BaseModel):
    id: int
    regulator: str
    circular_no: str
    title: str
    issue_date: Optional[str]
    effective_date: Optional[str]
    source_path: str
    clauses_count: int
    obligations_count: int


class CircularDetailOut(CircularSummaryOut):
    clauses: List[ClauseOut]


class ObligationOut(BaseModel):
    id: int
    clause_id: int
    doc_id: int
    regulator: str
    circular_no: str
    clause_ref: str
    page_no: int
    what: str
    who: str
    by_when: Optional[str]
    obligation_type: str
    recurrence: Optional[str]
    verbatim_quote: str
    confidence: float
    status: str
    ambiguity_flags: List[str]
    confidence_breakdown: Dict[str, float]
    summary: Optional[str]
    coverage_status: Optional[str] = None
    severity_band: Optional[str] = None
    severity_score: Optional[float] = None
    due_date: Optional[str] = None
    owner: Optional[str] = None
    policy_code: Optional[str] = None
    control_code: Optional[str] = None


class ActionItemOut(BaseModel):
    id: int
    gap_id: int
    title: str
    owner: str
    due_date: str
    acceptance_criteria: str
    external_ticket_id: Optional[str]
    status: str


class ReviewQueueItemOut(BaseModel):
    finding_id: int  # gap.id
    obligation_id: int
    doc_id: int
    regulator: str
    circular_no: str
    circular_title: str
    clause_ref: str
    page_no: int
    verbatim_quote: str
    what: str
    who: str
    by_when: Optional[str]
    obligation_type: str
    recurrence: Optional[str]
    confidence: float
    confidence_breakdown: Dict[str, float]
    ambiguity_flags: List[str]
    summary: Optional[str]
    coverage_status: str
    reasoning: str
    retrieval_score: float
    policy_code: Optional[str]
    policy_title: Optional[str]
    policy_text: Optional[str]
    control_code: Optional[str]
    control_description: Optional[str]
    control_system: Optional[str]
    control_owner: Optional[str]
    severity_score: float
    severity_band: str
    due_date: str
    status: str
    policy_redline: Optional[str]
    review_reason: Optional[str]
    reviewed_by: Optional[str]
    reviewed_at: Optional[str]
    action_items: List[ActionItemOut]


class ApproveRequest(BaseModel):
    actor: str = "Compliance Officer"
    reason: Optional[str] = "Approved after review gate verification"


class ActionItemEditIn(BaseModel):
    id: Optional[int] = None
    title: str
    owner: str
    due_date: str
    acceptance_criteria: str


class EditFindingRequest(BaseModel):
    actor: str = "Compliance Officer"
    reason: str = Field(default="Adjusted remediation details", min_length=1)
    severity_band: Optional[str] = None
    due_date: Optional[str] = None
    policy_redline: Optional[str] = None
    action_items: Optional[List[ActionItemEditIn]] = None


class RejectRequest(BaseModel):
    actor: str = "Compliance Officer"
    reason: str = Field(..., min_length=3, description="Rejection requires a documented reason")


class DashboardMetricsOut(BaseModel):
    total_documents: int
    total_clauses: int
    total_obligations: int
    pending_reviews: int
    approved_findings: int
    rejected_findings: int
    overdue_count: int
    upcoming_due_7d: int
    upcoming_due_30d: int
    by_severity: Dict[str, int]
    by_coverage: Dict[str, int]
    by_regulator: Dict[str, int]


class AuditEntryOut(BaseModel):
    id: int
    entity_type: str
    entity_id: int
    actor: str
    action: str
    before_json: Optional[Dict[str, Any]]
    after_json: Optional[Dict[str, Any]]
    reason: Optional[str]
    ts: str


class AuditPageOut(BaseModel):
    items: List[AuditEntryOut]
    total: int
    page: int
    page_size: int
