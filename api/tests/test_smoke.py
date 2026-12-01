"""Smoke tests covering auth/RBAC, PDF ingestion, clause count >= 20, quote substring match, coverage diversity, deterministic severity, assistant Q&A, and audit logs."""
import os
os.environ["REGWATCH_OFFLINE_EMBEDDINGS"] = "1"

from datetime import date
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from api.database import Base, get_db
from api.main import app, vstore
from api.models import AuditLog, Clause, Mapping, Obligation, RegulatoryDocument
from api.pipeline import compute_severity, ensure_seed_policies_and_controls
from api.vector_store import VectorIndexManager


def test_end_to_end_smoke(tmp_path):
    db_file = tmp_path / "test_regwatch.db"
    idx_file = tmp_path / "test_faiss.index"

    test_engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    test_vstore = VectorIndexManager(str(idx_file))

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    import api.main as main_mod
    main_mod.vstore = test_vstore

    with TestingSessionLocal() as db:
        ensure_seed_policies_and_controls(db, test_vstore)

    client = TestClient(app)

    # 0) Verify unauthenticated write endpoints are blocked (401)
    unauth = client.post("/pipeline/run", json={"use_samples": True})
    assert unauth.status_code == 401

    # Login as Analyst and Officer
    analyst_login = client.post("/auth/login", json={"email": "analyst@regwatch.local", "password": "Analyst@2026"})
    assert analyst_login.status_code == 200
    analyst_headers = {"Authorization": f"Bearer {analyst_login.json()['access_token']}"}

    officer_login = client.post("/auth/login", json={"email": "officer@regwatch.local", "password": "RegWatch@2026"})
    assert officer_login.status_code == 200
    officer_headers = {"Authorization": f"Bearer {officer_login.json()['access_token']}"}

    # 1) Run synchronous pipeline on bundled samples
    resp = client.post("/pipeline/run", json={"use_samples": True}, headers=officer_headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["documents_processed"] >= 4

    with TestingSessionLocal() as db:
        docs = db.query(RegulatoryDocument).all()
        assert len(docs) >= 4
        for doc in docs:
            clauses = db.query(Clause).filter(Clause.doc_id == doc.id).all()
            assert len(clauses) >= 20, f"{doc.circular_no} had only {len(clauses)} clauses"

        obligations = db.query(Obligation).all()
        assert len(obligations) >= 40
        for ob in obligations:
            cl = db.query(Clause).filter(Clause.id == ob.clause_id).first()
            assert ob.verbatim_quote in cl.text, f"Quote mismatch for obligation {ob.id}"

        coverages = {m.coverage_status for m in db.query(Mapping).all()}
        assert "COVERED" in coverages
        assert "PARTIAL" in coverages
        assert "NOT_COVERED" in coverages

    # 2) Deterministic severity bands check
    ref_today = date(2026, 11, 27)
    s_crit = compute_severity("NOT_COVERED", "Report incident within 6 hours", "within 6 hours", "2026-12-30", today=ref_today)
    assert s_crit["severity_band"] == "Critical"
    assert s_crit["due_date"] == "2026-12-04"

    s_low = compute_severity("COVERED", "Maintain basic records", "Ongoing", "2027-05-01", today=ref_today)
    assert s_low["severity_band"] == "Low"
    assert s_low["sla_days"] == 90

    # 3) RBAC + Review queue Approve & Reject create audit_log entries with before/after JSON
    queue = client.get("/review-queue").json()
    assert len(queue) >= 2
    first_id = queue[0]["finding_id"]
    second_id = queue[1]["finding_id"]

    # Analyst cannot approve (403 Forbidden)
    analyst_try = client.post(f"/findings/{first_id}/approve", json={"reason": "Try"}, headers=analyst_headers)
    assert analyst_try.status_code == 403

    # Officer can approve
    app_resp = client.post(f"/findings/{first_id}/approve", json={"actor": "Test Officer", "reason": "Verified evidence"}, headers=officer_headers)
    assert app_resp.status_code == 200

    rej_fail = client.post(f"/findings/{second_id}/reject", json={"actor": "Test Officer", "reason": ""}, headers=officer_headers)
    assert rej_fail.status_code == 422

    rej_resp = client.post(f"/findings/{second_id}/reject", json={"actor": "Test Officer", "reason": "Duplicate of existing control"}, headers=officer_headers)
    assert rej_resp.status_code == 200

    # 4) Policy Q&A Assistant grounded in approved policies
    qa_resp = client.post("/assistant/ask", json={"question": "Can we store customer payment data outside India?"}, headers=analyst_headers)
    assert qa_resp.status_code == 200
    assert len(qa_resp.json()["citations"]) >= 1

    login_audit = client.get("/audit?action=USER_LOGIN").json()
    assert login_audit["total"] >= 2

    audit_resp = client.get("/audit?page=1&page_size=20").json()
    actions = {item["action"]: item for item in audit_resp["items"]}
    assert "APPROVE_FINDING" in actions
    assert "REJECT_FINDING" in actions
    assert actions["APPROVE_FINDING"]["before_json"]["status"] == "PENDING_REVIEW"
    assert actions["APPROVE_FINDING"]["after_json"]["status"] == "APPROVED"
    assert actions["REJECT_FINDING"]["after_json"]["status"] == "REJECTED"

    app.dependency_overrides.clear()
