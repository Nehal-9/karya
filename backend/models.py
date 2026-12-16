from datetime import datetime, timezone
from sqlalchemy import Boolean, ForeignKey, Index, Integer, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase): pass
def stamp(): return datetime.now(timezone.utc).isoformat()

class Case(Base):
    __tablename__ = "cases"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    input_mode: Mapped[str] = mapped_column(String, nullable=False)
    source_text: Mapped[str] = mapped_column(Text, nullable=False)
    lifecycle_state: Mapped[str] = mapped_column(String, default="active", nullable=False)
    preceding_lifecycle_state: Mapped[str | None] = mapped_column(String)
    archived_at: Mapped[str | None] = mapped_column(String)
    is_plan_review_needed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[str] = mapped_column(String, default=stamp, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, default=stamp, onupdate=stamp, nullable=False)
    attachment = relationship("CaseAttachment", back_populates="case", uselist=False, cascade="all, delete-orphan")
    sections = relationship("ActionDeskSection", cascade="all, delete-orphan")
    deadlines = relationship("Deadline", cascade="all, delete-orphan")
    actions = relationship("Action", cascade="all, delete-orphan")
    drafts = relationship("Draft", cascade="all, delete-orphan")

class CaseAttachment(Base):
    __tablename__ = "case_attachments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE", onupdate="CASCADE"), unique=True)
    original_file_name: Mapped[str] = mapped_column(String, nullable=False)
    media_type: Mapped[str | None] = mapped_column(String)
    file_data: Mapped[bytes | None] = mapped_column(LargeBinary)
    created_at: Mapped[str] = mapped_column(String, default=stamp, nullable=False)
    case = relationship("Case", back_populates="attachment")

class ActionDeskSection(Base):
    __tablename__ = "case_action_desk_sections"
    __table_args__ = (UniqueConstraint("case_id", "section_name"), Index("idx_case_action_desk_sections_case_id", "case_id"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE", onupdate="CASCADE"), nullable=False)
    section_name: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_uncertain: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    uncertainty_explanation: Mapped[str | None] = mapped_column(Text)
    evidence_type: Mapped[str] = mapped_column(String, default="unresolved", nullable=False)
    source_evidence: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String, default=stamp, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, default=stamp, onupdate=stamp, nullable=False)

class Deadline(Base):
    __tablename__ = "deadlines"
    __table_args__ = (Index("idx_deadlines_case_id", "case_id"), Index("idx_deadlines_case_id_due_on_created_at", "case_id", "due_on", "created_at"), Index("idx_deadlines_due_on_completion_state", "due_on", "completion_state"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE", onupdate="CASCADE"), nullable=False)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    due_on: Mapped[str | None] = mapped_column(String)
    completion_state: Mapped[str] = mapped_column(String, default="incomplete", nullable=False)
    derived_state: Mapped[str] = mapped_column(String, nullable=False)
    source_evidence: Mapped[str | None] = mapped_column(Text)
    deadline_kind: Mapped[str] = mapped_column(String, default="exact", nullable=False)
    reference_date: Mapped[str | None] = mapped_column(String)
    relative_text: Mapped[str | None] = mapped_column(String(160))
    created_at: Mapped[str] = mapped_column(String, default=stamp, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, default=stamp, onupdate=stamp, nullable=False)

class Action(Base):
    __tablename__ = "actions"
    __table_args__ = (Index("idx_actions_case_id", "case_id"), Index("idx_actions_case_id_is_completed_priority_created_at", "case_id", "is_completed", "priority", "created_at"), Index("idx_actions_is_completed", "is_completed"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE", onupdate="CASCADE"), nullable=False)
    description: Mapped[str] = mapped_column(String(240), nullable=False)
    priority: Mapped[str] = mapped_column(String, nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    evidence_type: Mapped[str] = mapped_column(String, default="user_entered", nullable=False)
    source_evidence: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String, default=stamp, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, default=stamp, onupdate=stamp, nullable=False)

class Draft(Base):
    __tablename__ = "drafts"
    __table_args__ = (Index("idx_drafts_case_id", "case_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE", onupdate="CASCADE"), nullable=False)
    draft_type: Mapped[str] = mapped_column(String, nullable=False)
    recipient_details: Mapped[str | None] = mapped_column(Text)
    purpose_details: Mapped[str | None] = mapped_column(Text)
    subject: Mapped[str] = mapped_column(String(200), nullable=False, default="[Subject]")
    current_text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String, default=stamp, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, default=stamp, onupdate=stamp, nullable=False)
