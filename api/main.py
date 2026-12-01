"""FastAPI entrypoint for RegWatch compliance automation."""
import json
import logging
import os
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload
from api.config import settings
from api.database import Base, SessionLocal, engine, get_db
from api.models import (
    ActionItem,
    AuditLog,
    Clause,
    Control,
    Gap,
    Mapping,
    Obligation,
    Policy,
    RegulatoryDocument,
)
from api.pipeline import compute_severity, ensure_seed_policies_and_controls, run_pipeline
from api.schemas import (
    ActionItemOut,
    ApproveRequest,
    AuditEntryOut,
    AuditPageOut,
    CircularDetailOut,
    CircularSummaryOut,
    ClauseOut,
    DashboardMetricsOut,
    EditFindingRequest,
    ObligationOut,
    PipelineRunRequest,
    PipelineRunResponse,
    RejectRequest,
    ReviewQueueItemOut,
)
from api.vector_store import VectorIndexManager
from api import auth as auth_module
from api import library as library_module
from api.auth import require_auth, require_officer

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("regwatch.api")

app = FastAPI(title="RegWatch API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

vstore = VectorIndexManager()
library_module.set_vstore(vstore)
app.include_router(auth_module.router)
app.include_router(library_module.router)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    start = time.perf_counter()
    try:
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info("%s %s -> %d (%.1fms)", request.method, request.url.path, response.status_code, elapsed_ms)
        return response
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.exception("Unhandled error on %s %s (%.1fms): %s", request.method, request.url.path, elapsed_ms, exc)
        return JSONResponse(status_code=500, content={"detail": "Internal server error", "error": str(exc)})


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_seed_policies_and_controls(db, vstore)
        if (
            os.getenv("AUTO_SEED", "false").lower() == "true"
            and db.query(RegulatoryDocument).count() == 0
        ):
            logger.info("AUTO_SEED enabled and database empty; seeding sample circulars...")
            run_pipeline(db, vstore, use_samples=True)
    finally:
        db.close()


@app.get("/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "llm_provider": settings.llm_provider,
        "embeddings": settings.embeddings,
        "live_llm_configured": settings.has_real_llm_key,
    }


@app.post("/pipeline/run", response_model=PipelineRunResponse)
def trigger_pipeline(
    payload: PipelineRunRequest,
    user: Dict[str, str] = Depends(require_auth),
    db: Session = Depends(get_db),
):
    effective_doc_ids = payload.doc_ids
    if not effective_doc_ids and not payload.single_doc_filename and payload.use_scope:
        saved_scope = library_module._load_scope()
        if saved_scope:
            effective_doc_ids = saved_scope
    result = run_pipeline(
        db=db,
        vstore=vstore,
        doc_ids=effective_doc_ids,
        use_samples=payload.use_samples if not effective_doc_ids else False,
        single_doc_filename=payload.single_doc_filename,
    )
    return result


@app.get("/circulars", response_model=List[CircularSummaryOut])
def list_circulars(db: Session = Depends(get_db)):
    docs = db.query(RegulatoryDocument).order_by(RegulatoryDocument.id.asc()).all()
    out: List[CircularSummaryOut] = []
    for d in docs:
        clauses_count = db.query(Clause).filter(Clause.doc_id == d.id).count()
        obligations_count = (
            db.query(Obligation)
            .join(Clause, Obligation.clause_id == Clause.id)
            .filter(Clause.doc_id == d.id)
            .count()
        )
        out.append(
            CircularSummaryOut(
                id=d.id,
                regulator=d.regulator,
                circular_no=d.circular_no,
                title=d.title,
                issue_date=d.issue_date,
                effective_date=d.effective_date,
                source_path=d.source_path,
                clauses_count=clauses_count,
                obligations_count=obligations_count,
            )
        )
    return out


@app.get("/circulars/{doc_id}", response_model=CircularDetailOut)
def get_circular(doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(RegulatoryDocument).filter(RegulatoryDocument.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Circular not found")
    clauses = db.query(Clause).filter(Clause.doc_id == doc.id).order_by(Clause.id.asc()).all()
    obligations_count = (
        db.query(Obligation)
        .join(Clause, Obligation.clause_id == Clause.id)
        .filter(Clause.doc_id == doc.id)
        .count()
    )
    return CircularDetailOut(
        id=doc.id,
        regulator=doc.regulator,
        circular_no=doc.circular_no,
        title=doc.title,
        issue_date=doc.issue_date,
        effective_date=doc.effective_date,
        source_path=doc.source_path,
        clauses_count=len(clauses),
        obligations_count=obligations_count,
        clauses=[
            ClauseOut(id=c.id, doc_id=c.doc_id, clause_ref=c.clause_ref, page_no=c.page_no, text=c.text)
            for c in clauses
        ],
    )


@app.get("/circulars/{doc_id}/pdf")
def get_circular_pdf(doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(RegulatoryDocument).filter(RegulatoryDocument.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Circular not found")
    pdf_path = Path(doc.source_path)
    if not pdf_path.exists():
        candidate = settings.samples_dir / pdf_path.name
        if candidate.exists():
            pdf_path = candidate
        else:
            raise HTTPException(status_code=404, detail="PDF file missing on disk")
    return FileResponse(path=str(pdf_path), media_type="application/pdf", filename=pdf_path.name)


@app.get("/obligations", response_model=List[ObligationOut])
def list_obligations(
    doc_id: Optional[int] = Query(default=None),
    regulator: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    owner: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Obligation)
        .join(Clause, Obligation.clause_id == Clause.id)
        .join(RegulatoryDocument, Clause.doc_id == RegulatoryDocument.id)
        .options(
            joinedload(Obligation.clause).joinedload(Clause.document),
            joinedload(Obligation.mappings).joinedload(Mapping.policy),
            joinedload(Obligation.mappings).joinedload(Mapping.control),
            joinedload(Obligation.mappings).joinedload(Mapping.gaps),
        )
    )
    if doc_id is not None:
        q = q.filter(RegulatoryDocument.id == doc_id)
    if regulator:
        q = q.filter(RegulatoryDocument.regulator == regulator)

    rows = q.order_by(Obligation.id.asc()).all()
    results: List[ObligationOut] = []
    for ob in rows:
        cl = ob.clause
        doc = cl.document
        mp = ob.mappings[0] if ob.mappings else None
        gap = mp.gaps[0] if (mp and mp.gaps) else None
        resolved_owner = (
            (mp.control.owner if mp and mp.control else None)
            or (mp.policy.owner if mp and mp.policy else None)
            or "Unassigned"
        )
        if severity and (not gap or gap.severity_band.lower() != severity.lower()):
            continue
        if owner and owner.lower() not in resolved_owner.lower():
            continue

        results.append(
            ObligationOut(
                id=ob.id,
                clause_id=cl.id,
                doc_id=doc.id,
                regulator=doc.regulator,
                circular_no=doc.circular_no,
                clause_ref=cl.clause_ref,
                page_no=cl.page_no,
                what=ob.what,
                who=ob.who,
                by_when=ob.by_when,
                obligation_type=ob.obligation_type,
                recurrence=ob.recurrence,
                verbatim_quote=ob.verbatim_quote,
                confidence=ob.confidence,
                status=gap.status if gap else ob.status,
                ambiguity_flags=json.loads(ob.ambiguity_flags or "[]"),
                confidence_breakdown=json.loads(ob.confidence_breakdown or "{}"),
                summary=ob.summary,
                coverage_status=mp.coverage_status if mp else None,
                severity_band=gap.severity_band if gap else None,
                severity_score=gap.severity_score if gap else None,
                due_date=gap.due_date if gap else None,
                owner=resolved_owner,
                policy_code=mp.policy.policy_code if mp and mp.policy else None,
                control_code=mp.control.control_code if mp and mp.control else None,
            )
        )
    return results


def _serialize_gap_snapshot(gap: Gap) -> Dict[str, Any]:
    return {
        "status": gap.status,
        "severity_band": gap.severity_band,
        "severity_score": gap.severity_score,
        "due_date": gap.due_date,
        "policy_redline": gap.policy_redline,
        "review_reason": gap.review_reason,
        "action_items": [
            {
                "id": a.id,
                "title": a.title,
                "owner": a.owner,
                "due_date": a.due_date,
                "status": a.status,
            }
            for a in gap.action_items
        ],
    }


@app.get("/review-queue", response_model=List[ReviewQueueItemOut])
def get_review_queue(
    status: Optional[str] = Query(default=None),
    regulator: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    gaps = (
        db.query(Gap)
        .options(
            joinedload(Gap.action_items),
            joinedload(Gap.mapping).joinedload(Mapping.policy),
            joinedload(Gap.mapping).joinedload(Mapping.control),
            joinedload(Gap.mapping).joinedload(Mapping.obligation).joinedload(Obligation.clause).joinedload(Clause.document),
        )
        .order_by(Gap.severity_score.desc(), Gap.id.asc())
        .all()
    )
    items: List[ReviewQueueItemOut] = []
    for gap in gaps:
        if status and status != "ALL" and gap.status != status:
            continue
        mp = gap.mapping
        ob = mp.obligation
        cl = ob.clause
        doc = cl.document
        if regulator and doc.regulator != regulator:
            continue
        items.append(
            ReviewQueueItemOut(
                finding_id=gap.id,
                obligation_id=ob.id,
                doc_id=doc.id,
                regulator=doc.regulator,
                circular_no=doc.circular_no,
                circular_title=doc.title,
                clause_ref=cl.clause_ref,
                page_no=cl.page_no,
                verbatim_quote=ob.verbatim_quote,
                what=ob.what,
                who=ob.who,
                by_when=ob.by_when,
                obligation_type=ob.obligation_type,
                recurrence=ob.recurrence,
                confidence=ob.confidence,
                confidence_breakdown=json.loads(ob.confidence_breakdown or "{}"),
                ambiguity_flags=json.loads(ob.ambiguity_flags or "[]"),
                summary=ob.summary,
                coverage_status=mp.coverage_status,
                reasoning=mp.reasoning,
                retrieval_score=mp.retrieval_score,
                policy_code=mp.policy.policy_code if mp.policy else None,
                policy_title=mp.policy.title if mp.policy else None,
                policy_text=mp.policy.text if mp.policy else None,
                control_code=mp.control.control_code if mp.control else None,
                control_description=mp.control.description if mp.control else None,
                control_system=mp.control.system if mp.control else None,
                control_owner=mp.control.owner if mp.control else None,
                severity_score=gap.severity_score,
                severity_band=gap.severity_band,
                due_date=gap.due_date,
                status=gap.status,
                policy_redline=gap.policy_redline,
                review_reason=gap.review_reason,
                reviewed_by=gap.reviewed_by,
                reviewed_at=gap.reviewed_at.isoformat() if gap.reviewed_at else None,
                action_items=[
                    ActionItemOut(
                        id=a.id,
                        gap_id=a.gap_id,
                        title=a.title,
                        owner=a.owner,
                        due_date=a.due_date,
                        acceptance_criteria=a.acceptance_criteria,
                        external_ticket_id=a.external_ticket_id,
                        status=a.status,
                    )
                    for a in gap.action_items
                ],
            )
        )
    return items


@app.post("/findings/{finding_id}/approve")
def approve_finding(
    finding_id: int,
    payload: ApproveRequest,
    user: Dict[str, str] = Depends(require_officer),
    db: Session = Depends(get_db),
):
    gap = (
        db.query(Gap)
        .options(joinedload(Gap.action_items), joinedload(Gap.mapping).joinedload(Mapping.obligation))
        .filter(Gap.id == finding_id)
        .first()
    )
    if not gap:
        raise HTTPException(status_code=404, detail="Finding not found")

    actor_name = user.get("name") or payload.actor
    before = _serialize_gap_snapshot(gap)
    gap.status = "APPROVED"
    gap.review_reason = payload.reason
    gap.reviewed_by = actor_name
    gap.reviewed_at = datetime.now(timezone.utc)
    gap.mapping.obligation.status = "APPROVED"

    for idx, item in enumerate(gap.action_items, start=1):
        item.status = "OPEN"
        if not item.external_ticket_id:
            item.external_ticket_id = f"REG-{gap.id}-{idx}"

    db.flush()
    after = _serialize_gap_snapshot(gap)

    db.add(
        AuditLog(
            entity_type="gap",
            entity_id=gap.id,
            actor=actor_name,
            action="APPROVE_FINDING",
            before_json=json.dumps(before),
            after_json=json.dumps(after),
            reason=payload.reason,
            ts=datetime.now(timezone.utc),
        )
    )
    db.commit()
    return {"status": "APPROVED", "finding_id": gap.id}


@app.post("/findings/{finding_id}/edit")
def edit_finding(
    finding_id: int,
    payload: EditFindingRequest,
    user: Dict[str, str] = Depends(require_officer),
    db: Session = Depends(get_db),
):
    gap = (
        db.query(Gap)
        .options(joinedload(Gap.action_items), joinedload(Gap.mapping).joinedload(Mapping.obligation))
        .filter(Gap.id == finding_id)
        .first()
    )
    if not gap:
        raise HTTPException(status_code=404, detail="Finding not found")

    actor_name = user.get("name") or payload.actor
    before = _serialize_gap_snapshot(gap)
    if payload.severity_band and payload.severity_band in ("Critical", "High", "Medium", "Low"):
        gap.severity_band = payload.severity_band
    if payload.due_date:
        gap.due_date = payload.due_date
    if payload.policy_redline is not None:
        gap.policy_redline = payload.policy_redline

    if payload.action_items is not None:
        existing_map = {a.id: a for a in gap.action_items}
        for incoming in payload.action_items:
            if incoming.id and incoming.id in existing_map:
                target = existing_map[incoming.id]
                target.title = incoming.title
                target.owner = incoming.owner
                target.due_date = incoming.due_date
                target.acceptance_criteria = incoming.acceptance_criteria
            else:
                db.add(
                    ActionItem(
                        gap_id=gap.id,
                        title=incoming.title,
                        owner=incoming.owner,
                        due_date=incoming.due_date,
                        acceptance_criteria=incoming.acceptance_criteria,
                        status="DRAFT_BLOCKED" if gap.status == "PENDING_REVIEW" else "OPEN",
                    )
                )

    gap.status = "EDITED"
    gap.review_reason = payload.reason
    gap.reviewed_by = actor_name
    gap.reviewed_at = datetime.now(timezone.utc)
    gap.mapping.obligation.status = "EDITED"
    db.flush()

    after = _serialize_gap_snapshot(gap)
    db.add(
        AuditLog(
            entity_type="gap",
            entity_id=gap.id,
            actor=actor_name,
            action="EDIT_FINDING",
            before_json=json.dumps(before),
            after_json=json.dumps(after),
            reason=payload.reason,
            ts=datetime.now(timezone.utc),
        )
    )
    db.commit()
    return {"status": "EDITED", "finding_id": gap.id}


@app.post("/findings/{finding_id}/reject")
def reject_finding(
    finding_id: int,
    payload: RejectRequest,
    user: Dict[str, str] = Depends(require_officer),
    db: Session = Depends(get_db),
):
    if not payload.reason or not payload.reason.strip():
        raise HTTPException(status_code=422, detail="Rejection requires a non-empty reason")

    gap = (
        db.query(Gap)
        .options(joinedload(Gap.action_items), joinedload(Gap.mapping).joinedload(Mapping.obligation))
        .filter(Gap.id == finding_id)
        .first()
    )
    if not gap:
        raise HTTPException(status_code=404, detail="Finding not found")

    actor_name = user.get("name") or payload.actor
    before = _serialize_gap_snapshot(gap)
    gap.status = "REJECTED"
    gap.review_reason = payload.reason.strip()
    gap.reviewed_by = actor_name
    gap.reviewed_at = datetime.now(timezone.utc)
    gap.mapping.obligation.status = "REJECTED"

    for item in gap.action_items:
        item.status = "CANCELLED"

    db.flush()
    after = _serialize_gap_snapshot(gap)
    db.add(
        AuditLog(
            entity_type="gap",
            entity_id=gap.id,
            actor=actor_name,
            action="REJECT_FINDING",
            before_json=json.dumps(before),
            after_json=json.dumps(after),
            reason=payload.reason.strip(),
            ts=datetime.now(timezone.utc),
        )
    )
    db.commit()
    return {"status": "REJECTED", "finding_id": gap.id}


@app.get("/dashboard-metrics", response_model=DashboardMetricsOut)
def get_dashboard_metrics(db: Session = Depends(get_db)):
    today = date.today()
    in_7d = today + timedelta(days=7)
    in_30d = today + timedelta(days=30)

    total_documents = db.query(RegulatoryDocument).count()
    total_clauses = db.query(Clause).count()
    total_obligations = db.query(Obligation).count()

    gaps = (
        db.query(Gap)
        .options(
            joinedload(Gap.mapping)
            .joinedload(Mapping.obligation)
            .joinedload(Obligation.clause)
            .joinedload(Clause.document)
        )
        .all()
    )

    pending_reviews = 0
    approved_findings = 0
    rejected_findings = 0
    overdue_count = 0
    upcoming_due_7d = 0
    upcoming_due_30d = 0
    by_severity = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
    by_coverage = {"COVERED": 0, "PARTIAL": 0, "NOT_COVERED": 0}
    by_regulator: Dict[str, int] = {}

    for g in gaps:
        if g.status == "PENDING_REVIEW":
            pending_reviews += 1
        elif g.status in ("APPROVED", "EDITED"):
            approved_findings += 1
        elif g.status == "REJECTED":
            rejected_findings += 1

        if g.status != "REJECTED":
            by_severity[g.severity_band] = by_severity.get(g.severity_band, 0) + 1
            try:
                due = datetime.strptime(g.due_date, "%Y-%m-%d").date()
                if due < today:
                    overdue_count += 1
                else:
                    if due <= in_7d:
                        upcoming_due_7d += 1
                    if due <= in_30d:
                        upcoming_due_30d += 1
            except ValueError:
                pass

        cov = g.mapping.coverage_status
        by_coverage[cov] = by_coverage.get(cov, 0) + 1
        reg = g.mapping.obligation.clause.document.regulator
        by_regulator[reg] = by_regulator.get(reg, 0) + 1

    return DashboardMetricsOut(
        total_documents=total_documents,
        total_clauses=total_clauses,
        total_obligations=total_obligations,
        pending_reviews=pending_reviews,
        approved_findings=approved_findings,
        rejected_findings=rejected_findings,
        overdue_count=overdue_count,
        upcoming_due_7d=upcoming_due_7d,
        upcoming_due_30d=upcoming_due_30d,
        by_severity=by_severity,
        by_coverage=by_coverage,
        by_regulator=by_regulator,
    )


@app.get("/audit", response_model=AuditPageOut)
def get_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    action: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action == action)
    total = q.count()
    rows = q.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    items = [
        AuditEntryOut(
            id=r.id,
            entity_type=r.entity_type,
            entity_id=r.entity_id,
            actor=r.actor,
            action=r.action,
            before_json=json.loads(r.before_json) if r.before_json else None,
            after_json=json.loads(r.after_json) if r.after_json else None,
            reason=r.reason,
            ts=r.ts.isoformat() if r.ts else "",
        )
        for r in rows
    ]
    return AuditPageOut(items=items, total=total, page=page, page_size=page_size)


@app.post("/assistant/ask")
def ask_policy_assistant(
    payload: Dict[str, str],
    user: Dict[str, str] = Depends(require_auth),
):
    """Employee Q&A assistant grounded strictly in approved internal policies & controls."""
    question = (payload.get("question") or "").strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question is required.")

    top_policies, top_controls = vstore.hybrid_search_policies_controls(question, top_k=10, rerank_k=3)
    citations = []
    for p in top_policies:
        citations.append({
            "kind": "Policy",
            "code": f"{p['code']} §{p['section']}",
            "title": p.get("title", ""),
            "owner": p.get("owner", ""),
            "excerpt": p["text"],
            "score": p["hybrid_score"],
        })
    for c in top_controls[:2]:
        citations.append({
            "kind": "Control",
            "code": c["code"],
            "title": c.get("system", ""),
            "owner": c.get("owner", ""),
            "excerpt": c["text"],
            "score": c["hybrid_score"],
        })

    if not citations:
        return {
            "answer": "No approved internal policy or control matched your question. Please consult the Compliance Officer.",
            "citations": [],
        }

    lead = citations[0]
    answer = (
        f"Based on approved policy {lead['code']} ({lead['title'] or lead['kind']}): {lead['excerpt']} "
        f"Enforced by {citations[1]['code'] if len(citations) > 1 else lead['code']} "
        f"(Owner: {lead['owner'] or 'Compliance Team'})."
    )
    return {"answer": answer, "citations": citations}
