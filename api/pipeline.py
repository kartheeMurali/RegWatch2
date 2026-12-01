"""Synchronous, idempotent regulatory compliance pipeline for RegWatch."""
import csv
import hashlib
import json
import logging
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from pypdf import PdfReader
from sqlalchemy.orm import Session
from api.config import settings
from api.embeddings import embed_texts, vec_to_bytes
from api.llm_client import draft_remediation, extract_obligations, judge_mapping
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
from api.vector_store import VectorIndexManager

logger = logging.getLogger("regwatch.pipeline")

SAMPLE_METADATA: Dict[str, Dict[str, str]] = {
    "rbi_cyber_incident_reporting_2025.pdf": {
        "regulator": "RBI",
        "circular_no": "RBI/2025-26/114/DoS.CSITEG",
        "title": "Master Direction on Cyber Resilience, Incident Reporting, and Digital Payment Security Controls",
        "issue_date": "2026-10-15",
        "effective_date": "2026-12-10",
    },
    "sebi_csirf_security_controls_2025.pdf": {
        "regulator": "SEBI",
        "circular_no": "SEBI/HO/ITD-1/ITD_CSCEXT/P/CIR/2025/089",
        "title": "Cybersecurity and Cyber Resilience Framework (CSCRF) for SEBI Regulated Entities",
        "issue_date": "2026-10-25",
        "effective_date": "2027-01-15",
    },
    "dpdp_consent_breach_rules_2025.pdf": {
        "regulator": "DPDP",
        "circular_no": "MeitY/DPDP/RULES/2025/04",
        "title": "Digital Personal Data Protection Rules on Verifiable Consent, Breach Intimation, and Principal Rights",
        "issue_date": "2026-09-20",
        "effective_date": "2026-11-20",
    },
    "irdai_outsourcing_guidelines_2025.pdf": {
        "regulator": "IRDAI",
        "circular_no": "IRDAI/REG/OUT/2025/019",
        "title": "Master Circular on Outsourcing of Activities and Cloud Governance for Insurers",
        "issue_date": "2026-11-01",
        "effective_date": "2026-12-20",
    },
}

CLAUSE_HEADER_PATTERNS = [
    re.compile(r"^(Para\s+\d+(?:\.\d+)*)\s*[:.\-]?\s*(.+)$"),
    re.compile(r"^(Clause\s+\d+\([a-z0-9]+\))\s*[:.\-]?\s*(.+)$"),
    re.compile(r"^(\d+\.\d+(?:\.\d+)?)\s*[:.\-]?\s*(.+)$"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_seed_policies_and_controls(db: Session, vstore: VectorIndexManager) -> Tuple[int, int]:
    """Load policies.csv and controls.csv idempotently and ensure embeddings + FAISS index."""
    policies_csv = settings.samples_dir / "policies.csv"
    controls_csv = settings.samples_dir / "controls.csv"

    added_p = 0
    if db.query(Policy).count() == 0 and policies_csv.exists():
        with policies_csv.open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                db.add(
                    Policy(
                        policy_code=row["policy_code"].strip(),
                        section=row["section"].strip(),
                        title=row["title"].strip(),
                        text=row["text"].strip(),
                        owner=row["owner"].strip(),
                        version=row["version"].strip(),
                    )
                )
                added_p += 1

    added_c = 0
    if db.query(Control).count() == 0 and controls_csv.exists():
        with controls_csv.open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                db.add(
                    Control(
                        control_code=row["control_code"].strip(),
                        description=row["description"].strip(),
                        owner=row["owner"].strip(),
                        system=row["system"].strip(),
                        frequency=row["frequency"].strip(),
                    )
                )
                added_c += 1

    db.flush()
    vstore.rebuild_from_db(db)
    db.commit()
    return added_p, added_c


def parse_pdf_clauses(pdf_path: Path) -> List[Dict[str, Any]]:
    """Extract text per page via pypdf and split into clauses preserving clause_ref and page_no."""
    reader = PdfReader(str(pdf_path))
    clauses: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None

    for page_idx, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        for raw_line in raw_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if re.match(r"^Page\s+\d+$", line) or line.endswith("(contd.)"):
                continue

            matched_ref = None
            matched_rest = None
            for pat in CLAUSE_HEADER_PATTERNS:
                m = pat.match(line)
                if m:
                    matched_ref = m.group(1).strip()
                    matched_rest = m.group(2).strip()
                    break

            if matched_ref:
                if current:
                    current["text"] = re.sub(r"\s+", " ", current["text"]).strip()
                    clauses.append(current)
                current = {
                    "clause_ref": matched_ref,
                    "page_no": page_idx,
                    "text": f"{matched_ref}: {matched_rest}",
                }
            elif current is not None:
                current["text"] = f"{current['text']} {line}"

    if current:
        current["text"] = re.sub(r"\s+", " ", current["text"]).strip()
        clauses.append(current)

    return clauses


def compute_severity(
    coverage_status: str,
    what: str,
    by_when: Optional[str],
    effective_date_str: Optional[str],
    today: Optional[date] = None,
) -> Dict[str, Any]:
    """Deterministic severity score, band, SLA days, and due_date."""
    today = today or date.today()
    lower = f"{what} {by_when or ''}".lower()

    if coverage_status == "NOT_COVERED":
        score = 0.80
    elif coverage_status == "PARTIAL":
        score = 0.55
    else:
        score = 0.20

    if coverage_status != "COVERED":
        if any(k in lower for k in ["hours", "48 hours", "7 days", "2 hours", "4 hours", "6 hours", "15 minutes"]):
            score += 0.10
        if any(k in lower for k in ["breach", "incident", "cvss", "child", "mfa", "offline", "erasure", "byok", "red-team", "rpo"]):
            score += 0.08

    score = round(max(0.05, min(0.99, score)), 2)

    if score >= settings.severity_critical_min:
        band = "Critical"
        sla_days = settings.sla_critical_days
    elif score >= settings.severity_high_min:
        band = "High"
        sla_days = settings.sla_high_days
    elif score >= settings.severity_medium_min:
        band = "Medium"
        sla_days = settings.sla_medium_days
    else:
        band = "Low"
        sla_days = settings.sla_low_days

    due = today + timedelta(days=sla_days)
    if effective_date_str:
        try:
            eff = datetime.strptime(effective_date_str, "%Y-%m-%d").date()
            if eff < due:
                due = eff
        except ValueError:
            pass

    return {
        "severity_score": score,
        "severity_band": band,
        "sla_days": sla_days,
        "due_date": due.isoformat(),
    }


def compute_composite_confidence(
    quote_match_pass: bool,
    retrieval_score: float,
    llm_self_conf: float,
    self_consistency: float,
    ambiguity_flags: List[str],
) -> Tuple[float, Dict[str, float]]:
    """
    Weighted signals:
    - Quote-match pass (0.30)
    - Retrieval score of top mapped control/policy (0.25)
    - LLM self-confidence (0.20)
    - Self-consistency across 3 samples (0.15)
    - No ambiguity flags (0.10)
    Guardrail: if quote_match_pass is False, cap at 0.40.
    """
    q_sig = 1.0 if quote_match_pass else 0.0
    r_sig = max(0.0, min(1.0, float(retrieval_score)))
    l_sig = max(0.0, min(1.0, float(llm_self_conf)))
    c_sig = max(0.0, min(1.0, float(self_consistency)))
    a_sig = 1.0 if not ambiguity_flags else 0.0

    score = 0.30 * q_sig + 0.25 * r_sig + 0.20 * l_sig + 0.15 * c_sig + 0.10 * a_sig
    if not quote_match_pass:
        score = min(score, 0.40)

    breakdown = {
        "quote_match": round(q_sig, 3),
        "retrieval_score": round(r_sig, 3),
        "llm_confidence": round(l_sig, 3),
        "self_consistency": round(c_sig, 3),
        "no_ambiguity": round(a_sig, 3),
    }
    return round(score, 3), breakdown


def _infer_pdf_metadata(pdf_path: Path) -> Dict[str, str]:
    if pdf_path.name in SAMPLE_METADATA:
        return dict(SAMPLE_METADATA[pdf_path.name])

    reader = PdfReader(str(pdf_path))
    first_page = reader.pages[0].extract_text() if reader.pages else ""
    lines = [l.strip() for l in first_page.splitlines() if l.strip()]
    regulator = "REG"
    circular_no = pdf_path.stem.upper()
    title = pdf_path.stem.replace("_", " ").title()
    if lines and "|" in lines[0]:
        parts = [p.strip() for p in lines[0].split("|", 1)]
        regulator = parts[0]
        circular_no = parts[1]
    if len(lines) > 2:
        title = lines[2]
    return {
        "regulator": regulator,
        "circular_no": circular_no,
        "title": title,
        "issue_date": date.today().isoformat(),
        "effective_date": (date.today() + timedelta(days=30)).isoformat(),
    }


def run_pipeline(
    db: Session,
    vstore: VectorIndexManager,
    doc_ids: Optional[List[int]] = None,
    use_samples: bool = True,
    single_doc_filename: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute the full synchronous compliance pipeline idempotently."""
    ensure_seed_policies_and_controls(db, vstore)

    pdf_paths: List[Path] = []
    if doc_ids:
        docs = db.query(RegulatoryDocument).filter(RegulatoryDocument.id.in_(doc_ids)).all()
        pdf_paths = [Path(d.source_path) for d in docs if Path(d.source_path).exists()]
    elif single_doc_filename:
        candidate = settings.samples_dir / single_doc_filename
        if candidate.exists():
            pdf_paths = [candidate]
    elif use_samples:
        pdf_paths = sorted(settings.samples_dir.glob("*.pdf"))

    docs_processed = 0
    clauses_indexed = 0
    obligations_extracted = 0
    mappings_created = 0
    gaps_queued = 0
    coverage_counts = {"COVERED": 0, "PARTIAL": 0, "NOT_COVERED": 0}

    for pdf_path in pdf_paths:
        file_hash = sha256_file(pdf_path)
        existing_doc = db.query(RegulatoryDocument).filter(RegulatoryDocument.file_hash == file_hash).first()

        if existing_doc:
            existing_clauses = db.query(Clause).filter(Clause.doc_id == existing_doc.id).count()
            existing_obs = (
                db.query(Obligation)
                .join(Clause, Obligation.clause_id == Clause.id)
                .filter(Clause.doc_id == existing_doc.id)
                .count()
            )
            if existing_clauses > 0 and existing_obs > 0:
                # Idempotent: already processed
                continue
            doc = existing_doc
        else:
            meta = _infer_pdf_metadata(pdf_path)
            doc = RegulatoryDocument(
                regulator=meta["regulator"],
                circular_no=meta["circular_no"],
                title=meta["title"],
                issue_date=meta["issue_date"],
                effective_date=meta["effective_date"],
                source_path=str(pdf_path),
                file_hash=file_hash,
            )
            db.add(doc)
            db.flush()

        # Step 1: Parse clauses & embed
        parsed_clauses = parse_pdf_clauses(pdf_path)
        clause_objs: List[Clause] = []
        if db.query(Clause).filter(Clause.doc_id == doc.id).count() == 0 and parsed_clauses:
            embeddings = embed_texts([c["text"] for c in parsed_clauses])
            for c_data, vec in zip(parsed_clauses, embeddings):
                cl = Clause(
                    doc_id=doc.id,
                    clause_ref=c_data["clause_ref"],
                    page_no=c_data["page_no"],
                    text=c_data["text"],
                    embedding=vec_to_bytes(vec),
                )
                db.add(cl)
                clause_objs.append(cl)
            db.flush()
            clauses_indexed += len(clause_objs)
            vstore.rebuild_from_db(db)
        else:
            clause_objs = db.query(Clause).filter(Clause.doc_id == doc.id).all()

        # Step 2-7 per clause
        for cl in clause_objs:
            if db.query(Obligation).filter(Obligation.clause_id == cl.id).count() > 0:
                continue

            ext = extract_obligations(cl.clause_ref, cl.text)
            self_consistency = float(ext.get("self_consistency", 0.9))
            for item in ext.get("obligations", []):
                quote = str(item.get("verbatim_quote", "")).strip()
                quote_match = bool(quote) and (quote in cl.text)
                flags: List[str] = []
                if not quote_match:
                    flags.append("QUOTE_MISMATCH")

                # Step 3: Hybrid search & LLM Judge
                top_policies, top_controls = vstore.hybrid_search_policies_controls(
                    f"{item.get('what', '')} {quote}",
                    top_k=settings.retrieval_top_k,
                    rerank_k=settings.rerank_top_k,
                )
                best_policy = top_policies[0] if top_policies else None
                best_control = top_controls[0] if top_controls else None
                retrieval_score = max(
                    float((best_policy or {}).get("hybrid_score", 0.0)),
                    float((best_control or {}).get("hybrid_score", 0.0)),
                )
                # Boost retrieval score slightly into realistic [0,1] band for dense+lexical matches
                calibrated_retrieval = min(1.0, retrieval_score * 1.25)
                if calibrated_retrieval < 0.25:
                    flags.append("LOW_RETRIEVAL_MATCH")

                judgment = judge_mapping(item, best_policy, best_control)
                coverage_status = judgment["coverage_status"]
                coverage_counts[coverage_status] = coverage_counts.get(coverage_status, 0) + 1

                composite_conf, breakdown = compute_composite_confidence(
                    quote_match_pass=quote_match,
                    retrieval_score=calibrated_retrieval,
                    llm_self_conf=float(item.get("confidence", 0.85)),
                    self_consistency=self_consistency,
                    ambiguity_flags=flags,
                )

                # Step 4: Gap analysis
                sev = compute_severity(
                    coverage_status=coverage_status,
                    what=str(item.get("what", "")),
                    by_when=item.get("by_when"),
                    effective_date_str=doc.effective_date,
                )

                # Step 5: Draft Outputs
                remediation = draft_remediation(
                    regulator=doc.regulator,
                    clause_ref=cl.clause_ref,
                    obligation=item,
                    coverage_status=coverage_status,
                    candidate_policy=best_policy,
                    candidate_control=best_control,
                    due_date=sev["due_date"],
                )

                # Step 6: Plain-language change brief
                ctrl_str = f"{best_control['code']} ({best_control['system']})" if best_control else "Unmapped System"
                pol_str = f"{best_policy['code']} §{best_policy['section']}" if best_policy else "No matching policy"
                flag_note = f" Flags: {', '.join(flags)}." if flags else ""
                brief = (
                    f"{doc.regulator} {cl.clause_ref} ({doc.circular_no}) requires {item['who']} to "
                    f"{item['what'][0].lower() + item['what'][1:] if item['what'] else ''} "
                    f"Mapped to {pol_str} and {ctrl_str} as {coverage_status}.{flag_note}"
                )

                ob = Obligation(
                    clause_id=cl.id,
                    what=str(item.get("what", "")),
                    who=str(item.get("who", "Regulated Entity")),
                    by_when=item.get("by_when"),
                    obligation_type=str(item.get("obligation_type", "Technical Control")),
                    recurrence=item.get("recurrence"),
                    verbatim_quote=quote or cl.text[:160],
                    confidence=composite_conf,
                    status="PENDING_REVIEW",
                    ambiguity_flags=json.dumps(flags),
                    confidence_breakdown=json.dumps(breakdown),
                    summary=brief,
                )
                db.add(ob)
                db.flush()
                obligations_extracted += 1

                mp = Mapping(
                    obligation_id=ob.id,
                    policy_id=best_policy["id"] if best_policy else None,
                    control_id=best_control["id"] if best_control else None,
                    coverage_status=coverage_status,
                    reasoning=judgment["reasoning"],
                    confidence=float(judgment["confidence"]),
                    retrieval_score=round(calibrated_retrieval, 3),
                )
                db.add(mp)
                db.flush()
                mappings_created += 1

                # Step 7: Queue for Review (blocks task publication until approval)
                gap = Gap(
                    mapping_id=mp.id,
                    severity_score=sev["severity_score"],
                    severity_band=sev["severity_band"],
                    due_date=sev["due_date"],
                    status="PENDING_REVIEW",
                    policy_redline=remediation["policy_redline"],
                )
                db.add(gap)
                db.flush()
                gaps_queued += 1

                for task in remediation["action_items"]:
                    db.add(
                        ActionItem(
                            gap_id=gap.id,
                            title=task["title"],
                            owner=task["owner"],
                            due_date=task["due_date"],
                            acceptance_criteria=task["acceptance_criteria"],
                            external_ticket_id=None,
                            status="DRAFT_BLOCKED",
                        )
                    )

                db.add(
                    AuditLog(
                        entity_type="gap",
                        entity_id=gap.id,
                        actor="RegWatch Pipeline",
                        action="QUEUED_FOR_REVIEW",
                        before_json=None,
                        after_json=json.dumps({
                            "coverage_status": coverage_status,
                            "severity_band": sev["severity_band"],
                            "due_date": sev["due_date"],
                            "status": "PENDING_REVIEW",
                        }),
                        reason=f"Extracted from {doc.regulator} {cl.clause_ref} (p.{cl.page_no})",
                        ts=datetime.now(timezone.utc),
                    )
                )

        docs_processed += 1

    db.commit()
    return {
        "status": "completed",
        "documents_processed": docs_processed,
        "clauses_indexed": clauses_indexed,
        "obligations_extracted": obligations_extracted,
        "mappings_created": mappings_created,
        "gaps_queued": gaps_queued,
        "coverage_breakdown": coverage_counts,
    }
