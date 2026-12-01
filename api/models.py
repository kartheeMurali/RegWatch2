"""SQLAlchemy ORM models matching the RegWatch SQLite schema."""
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from api.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RegulatoryDocument(Base):
    __tablename__ = "regulatory_documents"

    id = Column(Integer, primary_key=True, index=True)
    regulator = Column(String(64), nullable=False, index=True)
    circular_no = Column(String(128), nullable=False)
    title = Column(String(512), nullable=False)
    issue_date = Column(String(32), nullable=True)
    effective_date = Column(String(32), nullable=True)
    source_path = Column(String(512), nullable=False)
    file_hash = Column(String(64), nullable=False, unique=True, index=True)

    clauses = relationship("Clause", back_populates="document", cascade="all, delete-orphan")


class Clause(Base):
    __tablename__ = "clauses"

    id = Column(Integer, primary_key=True, index=True)
    doc_id = Column(Integer, ForeignKey("regulatory_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    clause_ref = Column(String(64), nullable=False)
    page_no = Column(Integer, nullable=False, default=1)
    text = Column(Text, nullable=False)
    embedding = Column(LargeBinary, nullable=True)

    document = relationship("RegulatoryDocument", back_populates="clauses")
    obligations = relationship("Obligation", back_populates="clause", cascade="all, delete-orphan")


class Obligation(Base):
    __tablename__ = "obligations"

    id = Column(Integer, primary_key=True, index=True)
    clause_id = Column(Integer, ForeignKey("clauses.id", ondelete="CASCADE"), nullable=False, index=True)
    what = Column(Text, nullable=False)
    who = Column(String(256), nullable=False)
    by_when = Column(String(256), nullable=True)
    obligation_type = Column(String(64), nullable=False)
    recurrence = Column(String(64), nullable=True)
    verbatim_quote = Column(Text, nullable=False)
    confidence = Column(Float, nullable=False, default=0.0)
    status = Column(String(32), nullable=False, default="PENDING_REVIEW")
    ambiguity_flags = Column(Text, nullable=True, default="[]")
    confidence_breakdown = Column(Text, nullable=True, default="{}")
    summary = Column(Text, nullable=True)

    clause = relationship("Clause", back_populates="obligations")
    mappings = relationship("Mapping", back_populates="obligation", cascade="all, delete-orphan")


class Policy(Base):
    __tablename__ = "policies"

    id = Column(Integer, primary_key=True, index=True)
    policy_code = Column(String(64), nullable=False, index=True)
    section = Column(String(64), nullable=False)
    title = Column(String(256), nullable=False)
    text = Column(Text, nullable=False)
    owner = Column(String(128), nullable=False)
    version = Column(String(32), nullable=False)
    embedding = Column(LargeBinary, nullable=True)


class Control(Base):
    __tablename__ = "controls"

    id = Column(Integer, primary_key=True, index=True)
    control_code = Column(String(64), nullable=False, unique=True, index=True)
    description = Column(Text, nullable=False)
    owner = Column(String(128), nullable=False)
    system = Column(String(256), nullable=False)
    frequency = Column(String(64), nullable=False)
    embedding = Column(LargeBinary, nullable=True)


class Mapping(Base):
    __tablename__ = "mappings"

    id = Column(Integer, primary_key=True, index=True)
    obligation_id = Column(Integer, ForeignKey("obligations.id", ondelete="CASCADE"), nullable=False, index=True)
    policy_id = Column(Integer, ForeignKey("policies.id", ondelete="SET NULL"), nullable=True)
    control_id = Column(Integer, ForeignKey("controls.id", ondelete="SET NULL"), nullable=True)
    coverage_status = Column(String(32), nullable=False, index=True)  # COVERED | PARTIAL | NOT_COVERED
    reasoning = Column(Text, nullable=False)
    confidence = Column(Float, nullable=False, default=0.0)
    retrieval_score = Column(Float, nullable=False, default=0.0)

    obligation = relationship("Obligation", back_populates="mappings")
    policy = relationship("Policy")
    control = relationship("Control")
    gaps = relationship("Gap", back_populates="mapping", cascade="all, delete-orphan")


class Gap(Base):
    __tablename__ = "gaps"

    id = Column(Integer, primary_key=True, index=True)
    mapping_id = Column(Integer, ForeignKey("mappings.id", ondelete="CASCADE"), nullable=False, index=True)
    severity_score = Column(Float, nullable=False)
    severity_band = Column(String(32), nullable=False, index=True)  # Critical | High | Medium | Low
    due_date = Column(String(32), nullable=False)
    status = Column(String(32), nullable=False, default="PENDING_REVIEW", index=True)  # PENDING_REVIEW | APPROVED | EDITED | REJECTED
    policy_redline = Column(Text, nullable=True)
    review_reason = Column(Text, nullable=True)
    reviewed_by = Column(String(128), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)

    mapping = relationship("Mapping", back_populates="gaps")
    action_items = relationship("ActionItem", back_populates="gap", cascade="all, delete-orphan")


class ActionItem(Base):
    __tablename__ = "action_items"

    id = Column(Integer, primary_key=True, index=True)
    gap_id = Column(Integer, ForeignKey("gaps.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(512), nullable=False)
    owner = Column(String(128), nullable=False)
    due_date = Column(String(32), nullable=False)
    acceptance_criteria = Column(Text, nullable=False)
    external_ticket_id = Column(String(64), nullable=True)
    status = Column(String(32), nullable=False, default="DRAFT_BLOCKED")  # DRAFT_BLOCKED | OPEN | CANCELLED | COMPLETED

    gap = relationship("Gap", back_populates="action_items")


class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(Integer, primary_key=True, index=True)
    entity_type = Column(String(64), nullable=False, index=True)
    entity_id = Column(Integer, nullable=False, index=True)
    actor = Column(String(128), nullable=False)
    action = Column(String(64), nullable=False, index=True)
    before_json = Column(Text, nullable=True)
    after_json = Column(Text, nullable=True)
    reason = Column(Text, nullable=True)
    ts = Column(DateTime, nullable=False, default=utcnow, index=True)
