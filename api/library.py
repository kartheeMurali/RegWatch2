"""
Document library endpoints:
- POST /library/upload          → upload company policy PDF or regulatory circular
- POST /library/fetch-web       → agent fetches a regulatory doc URL and ingests it
- GET  /library/documents       → list all documents in DB with kind (company|regulatory)
- DELETE /library/documents/{id} → remove a document and its derived data
- POST /library/set-scope       → set which doc_ids are "in scope" for next pipeline run
- GET  /library/scope           → return current scope
"""
import hashlib
import json
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from api.auth import require_auth
from api.config import settings
from api.database import get_db
from api.embeddings import embed_texts, vec_to_bytes
from api.models import AuditLog, Clause, Gap, Mapping, Obligation, Policy, RegulatoryDocument
from api.pipeline import parse_pdf_clauses
from api.vector_store import VectorIndexManager

logger = logging.getLogger("regwatch.library")

router = APIRouter(prefix="/library", tags=["library"])

# ── Scope persistence (simple JSON file in data/) ──────────────────────────
SCOPE_FILE = Path(settings.faiss_index_path).parent / "scope.json"

# shared vstore (injected from main)
_vstore: Optional[VectorIndexManager] = None


def set_vstore(vs: VectorIndexManager) -> None:
    global _vstore
    _vstore = vs


def _load_scope() -> List[int]:
    if SCOPE_FILE.exists():
        try:
            return json.loads(SCOPE_FILE.read_text())
        except Exception:
            pass
    return []


def _save_scope(doc_ids: List[int]) -> None:
    SCOPE_FILE.parent.mkdir(parents=True, exist_ok=True)
    SCOPE_FILE.write_text(json.dumps(doc_ids))


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ── Schemas ────────────────────────────────────────────────────────────────

class DocumentListItem(BaseModel):
    id: int
    regulator: str
    circular_no: str
    title: str
    issue_date: Optional[str]
    effective_date: Optional[str]
    source_path: str
    kind: str              # "company" | "regulatory"
    clauses_count: int
    obligations_count: int
    in_scope: bool


class FetchWebRequest(BaseModel):
    url: str
    regulator: str = "WEB"
    circular_no: str = ""
    title: str = ""
    kind: str = "regulatory"   # "company" | "regulatory"


class SetScopeRequest(BaseModel):
    doc_ids: List[int]


class ScopeResponse(BaseModel):
    doc_ids: List[int]


# ── Helpers ────────────────────────────────────────────────────────────────

def _doc_kind(doc: RegulatoryDocument) -> str:
    """Infer kind from regulator label (company policies start with 'COMPANY')."""
    return "company" if doc.regulator.upper().startswith("COMPANY") else "regulatory"


def _save_pdf(data: bytes, filename: str, kind: str) -> Path:
    """Save uploaded/fetched PDF bytes to data/<kind>/ and return the path."""
    dest_dir = Path(settings.faiss_index_path).parent / kind
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / filename
    dest.write_bytes(data)
    return dest


# ── Routes ─────────────────────────────────────────────────────────────────

@router.get("/documents", response_model=List[DocumentListItem])
def list_documents(db: Session = Depends(get_db)):
    scope = set(_load_scope())
    docs = db.query(RegulatoryDocument).order_by(RegulatoryDocument.id.asc()).all()
    out = []
    for d in docs:
        c_cnt = db.query(Clause).filter(Clause.doc_id == d.id).count()
        o_cnt = (
            db.query(Obligation)
            .join(Clause, Obligation.clause_id == Clause.id)
            .filter(Clause.doc_id == d.id)
            .count()
        )
        out.append(
            DocumentListItem(
                id=d.id,
                regulator=d.regulator,
                circular_no=d.circular_no,
                title=d.title,
                issue_date=d.issue_date,
                effective_date=d.effective_date,
                source_path=d.source_path,
                kind=_doc_kind(d),
                clauses_count=c_cnt,
                obligations_count=o_cnt,
                in_scope=(d.id in scope),
            )
        )
    return out


@router.post("/upload", response_model=DocumentListItem)
async def upload_document(
    file: UploadFile = File(...),
    regulator: str = Form(default="COMPANY"),
    circular_no: str = Form(default=""),
    title: str = Form(default=""),
    kind: str = Form(default="company"),          # company | regulatory
    issue_date: str = Form(default=""),
    effective_date: str = Form(default=""),
    user: Dict[str, str] = Depends(require_auth),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    data = await file.read()
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(data) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds 50 MB limit.")

    file_hash = _sha256_bytes(data)
    existing = db.query(RegulatoryDocument).filter(RegulatoryDocument.file_hash == file_hash).first()
    if existing:
        scope = set(_load_scope())
        c_cnt = db.query(Clause).filter(Clause.doc_id == existing.id).count()
        o_cnt = (
            db.query(Obligation)
            .join(Clause, Obligation.clause_id == Clause.id)
            .filter(Clause.doc_id == existing.id)
            .count()
        )
        return DocumentListItem(
            id=existing.id, regulator=existing.regulator, circular_no=existing.circular_no,
            title=existing.title, issue_date=existing.issue_date, effective_date=existing.effective_date,
            source_path=existing.source_path, kind=_doc_kind(existing),
            clauses_count=c_cnt, obligations_count=o_cnt, in_scope=(existing.id in scope),
        )

    # Sanitize filename
    safe_name = "".join(c if c.isalnum() or c in "-_." else "_" for c in Path(file.filename).name)
    dest = _save_pdf(data, safe_name, kind)

    regulator_label = f"COMPANY" if kind == "company" else regulator.upper()
    circ_no = circular_no or safe_name.replace(".pdf", "").replace("_", "-").upper()
    doc_title = title or safe_name.replace(".pdf", "").replace("_", " ").title()

    doc = RegulatoryDocument(
        regulator=regulator_label,
        circular_no=circ_no,
        title=doc_title,
        issue_date=issue_date or datetime.now(timezone.utc).date().isoformat(),
        effective_date=effective_date or "",
        source_path=str(dest),
        file_hash=file_hash,
    )
    db.add(doc)
    db.flush()

    # If this is a company policy PDF, also parse its sections into the internal `policies` table
    # and rebuild the FAISS index so regulatory circulars are checked against it.
    if kind == "company":
        parsed_sections = parse_pdf_clauses(dest)
        if not parsed_sections:
            from pypdf import PdfReader
            reader = PdfReader(str(dest))
            for p_idx, page in enumerate(reader.pages, start=1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    parsed_sections.append({"clause_ref": f"Page {p_idx}", "page_no": p_idx, "text": txt})
        if parsed_sections:
            embs = embed_texts([f"{circ_no} {s['clause_ref']} {doc_title}: {s['text']}" for s in parsed_sections])
            for sec, vec in zip(parsed_sections, embs):
                db.add(
                    Policy(
                        policy_code=circ_no,
                        section=sec["clause_ref"],
                        title=doc_title,
                        text=sec["text"],
                        owner=user.get("name", "Compliance Team"),
                        version="uploaded",
                        embedding=vec_to_bytes(vec),
                    )
                )
            db.flush()
            if _vstore:
                _vstore.rebuild_from_db(db)

    db.add(AuditLog(
        entity_type="regulatory_document", entity_id=doc.id,
        actor=user.get("name", "Upload UI"), action="DOCUMENT_UPLOADED",
        before_json=None,
        after_json=json.dumps({"title": doc_title, "kind": kind, "regulator": regulator_label}),
        reason=f"User uploaded {safe_name}",
        ts=datetime.now(timezone.utc),
    ))
    db.commit()
    logger.info("Uploaded %s as doc_id=%d (kind=%s)", safe_name, doc.id, kind)
    return DocumentListItem(
        id=doc.id, regulator=doc.regulator, circular_no=doc.circular_no,
        title=doc.title, issue_date=doc.issue_date, effective_date=doc.effective_date,
        source_path=doc.source_path, kind=kind, clauses_count=0, obligations_count=0, in_scope=False,
    )


@router.post("/fetch-web", response_model=DocumentListItem)
def fetch_web_document(
    payload: FetchWebRequest,
    user: Dict[str, str] = Depends(require_auth),
    db: Session = Depends(get_db),
):
    """
    Fetch a PDF from a public URL (RBI, SEBI, MeitY, IRDAI circulars portal).
    Validates Content-Type, enforces 20 MB cap, deduplicates by SHA-256.
    """
    url = payload.url.strip()
    if not (url.startswith("http://") or url.startswith("https://")):
        raise HTTPException(status_code=400, detail="URL must start with http:// or https://")

    # Allow-list of trusted regulatory domains
    TRUSTED_DOMAINS = [
        "rbi.org.in", "sebi.gov.in", "meity.gov.in", "irdai.gov.in",
        "finmin.nic.in", "mca.gov.in", "npci.org.in", "uidai.gov.in",
        "cert-in.org.in",
    ]
    from urllib.parse import urlparse
    host = urlparse(url).netloc.lower().lstrip("www.")
    if not any(host == d or host.endswith("." + d) for d in TRUSTED_DOMAINS):
        raise HTTPException(
            status_code=403,
            detail=(
                f"Domain '{host}' is not in the trusted regulatory domain allow-list. "
                "Permitted domains: " + ", ".join(TRUSTED_DOMAINS)
            ),
        )

    try:
        with httpx.Client(timeout=30.0, follow_redirects=True) as client:
            resp = client.get(url, headers={"User-Agent": "RegWatch-Compliance-Agent/1.0"})
            resp.raise_for_status()
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=502, detail=f"Remote server returned {e.response.status_code}")
    except httpx.RequestError as e:
        raise HTTPException(status_code=502, detail=f"Network error fetching URL: {e}")

    ct = resp.headers.get("content-type", "")
    if "pdf" not in ct.lower() and not url.lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail=f"URL did not return a PDF (Content-Type: {ct})")

    data = resp.content
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Remote PDF exceeds 20 MB limit.")

    file_hash = _sha256_bytes(data)
    existing = db.query(RegulatoryDocument).filter(RegulatoryDocument.file_hash == file_hash).first()
    if existing:
        scope = set(_load_scope())
        c_cnt = db.query(Clause).filter(Clause.doc_id == existing.id).count()
        o_cnt = (
            db.query(Obligation)
            .join(Clause, Obligation.clause_id == Clause.id)
            .filter(Clause.doc_id == existing.id)
            .count()
        )
        return DocumentListItem(
            id=existing.id, regulator=existing.regulator, circular_no=existing.circular_no,
            title=existing.title, issue_date=existing.issue_date, effective_date=existing.effective_date,
            source_path=existing.source_path, kind=_doc_kind(existing),
            clauses_count=c_cnt, obligations_count=o_cnt, in_scope=(existing.id in scope),
        )

    # Derive filename from URL path
    url_path = urlparse(url).path
    raw_name = Path(url_path).name or "regulatory_circular.pdf"
    safe_name = "".join(c if c.isalnum() or c in "-_." else "_" for c in raw_name)
    if not safe_name.lower().endswith(".pdf"):
        safe_name += ".pdf"

    kind = payload.kind
    dest = _save_pdf(data, safe_name, kind)

    regulator_label = payload.regulator.upper() or "WEB"
    circ_no = payload.circular_no or safe_name.replace(".pdf", "").replace("_", "-").upper()
    doc_title = payload.title or circ_no.replace("-", " ").title()

    doc = RegulatoryDocument(
        regulator=regulator_label,
        circular_no=circ_no,
        title=doc_title,
        issue_date=datetime.now(timezone.utc).date().isoformat(),
        effective_date="",
        source_path=str(dest),
        file_hash=file_hash,
    )
    db.add(doc)
    db.flush()
    db.add(AuditLog(
        entity_type="regulatory_document", entity_id=doc.id,
        actor="Web Fetch Agent", action="DOCUMENT_FETCHED_WEB",
        before_json=None,
        after_json=json.dumps({"url": url, "title": doc_title, "kind": kind}),
        reason=f"Agent fetched {url}",
        ts=datetime.now(timezone.utc),
    ))
    db.commit()
    logger.info("Fetched %s as doc_id=%d (kind=%s)", url, doc.id, kind)
    return DocumentListItem(
        id=doc.id, regulator=doc.regulator, circular_no=doc.circular_no,
        title=doc.title, issue_date=doc.issue_date, effective_date=doc.effective_date,
        source_path=doc.source_path, kind=kind, clauses_count=0, obligations_count=0, in_scope=False,
    )


@router.delete("/documents/{doc_id}")
def delete_document(
    doc_id: int,
    user: Dict[str, str] = Depends(require_auth),
    db: Session = Depends(get_db),
):
    doc = db.query(RegulatoryDocument).filter(RegulatoryDocument.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Cascade: delete obligations → mappings → gaps → action_items via ORM cascade
    clauses = db.query(Clause).filter(Clause.doc_id == doc.id).all()
    for cl in clauses:
        for ob in cl.obligations:
            for mp in ob.mappings:
                for gap in mp.gaps:
                    for ai in gap.action_items:
                        db.delete(ai)
                    db.delete(gap)
                db.delete(mp)
            db.delete(ob)
        db.delete(cl)
    db.delete(doc)
    db.add(AuditLog(
        entity_type="regulatory_document", entity_id=doc_id,
        actor="Library UI", action="DOCUMENT_DELETED",
        before_json=json.dumps({"title": doc.title, "circular_no": doc.circular_no}),
        after_json=None,
        reason="User removed document from library",
        ts=datetime.now(timezone.utc),
    ))
    db.commit()

    # Remove scope if present
    scope = _load_scope()
    if doc_id in scope:
        _save_scope([x for x in scope if x != doc_id])

    # Rebuild FAISS index without deleted document
    if _vstore:
        db2 = next(get_db())
        try:
            _vstore.rebuild_from_db(db2)
        finally:
            db2.close()

    return {"deleted": doc_id}


@router.post("/set-scope", response_model=ScopeResponse)
def set_scope(
    payload: SetScopeRequest,
    user: Dict[str, str] = Depends(require_auth),
    db: Session = Depends(get_db),
):
    """Persist the set of doc_ids that Run Scan will process next."""
    # Validate all IDs exist
    existing_ids = {r.id for r in db.query(RegulatoryDocument.id).all()}
    invalid = [i for i in payload.doc_ids if i not in existing_ids]
    if invalid:
        raise HTTPException(status_code=400, detail=f"Unknown document IDs: {invalid}")
    _save_scope(payload.doc_ids)
    return ScopeResponse(doc_ids=payload.doc_ids)


@router.get("/scope", response_model=ScopeResponse)
def get_scope():
    return ScopeResponse(doc_ids=_load_scope())


@router.get("/trusted-domains")
def trusted_domains() -> Dict[str, Any]:
    return {
        "domains": [
            {"domain": "rbi.org.in", "label": "Reserve Bank of India"},
            {"domain": "sebi.gov.in", "label": "SEBI"},
            {"domain": "meity.gov.in", "label": "MeitY / DPDP"},
            {"domain": "irdai.gov.in", "label": "IRDAI"},
            {"domain": "finmin.nic.in", "label": "Ministry of Finance"},
            {"domain": "npci.org.in", "label": "NPCI"},
            {"domain": "cert-in.org.in", "label": "CERT-In"},
        ]
    }
