from datetime import date, datetime, timedelta, timezone
import logging
import re
import os
from pathlib import PurePosixPath
from enum import Enum
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from database import engine, get_session
from models import Base, Case, CaseAttachment, ActionDeskSection, Deadline, Action, Draft

app = FastAPI(title="Karya Action Desk")
logger = logging.getLogger(__name__)
FRONTEND_ORIGINS = [origin.strip() for origin in os.getenv("FRONTEND_ORIGINS", "http://localhost:5000,http://127.0.0.1:5000,https://sb-58924304-aaa4-4aeb-8c9c-b4c17f22f9af-port-5000.vibecodearena.ai").split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=FRONTEND_ORIGINS, allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"], allow_headers=["Content-Type", "Accept"], allow_credentials=False)
SECTIONS = ["plain_language_explanation", "important_dates_and_deadlines", "required_documents_or_information", "obligations_and_requirements", "recommended_next_steps", "potential_follow_up_actions", "questions_to_ask", "uncertainties"]
MISSING = "Not identified from the supplied information"
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
ALLOWED_ATTACHMENT_TYPES = {"application/pdf", "text/plain", "image/png", "image/jpeg", "application/msword", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
ALLOWED_ATTACHMENT_EXTENSIONS = {".pdf", ".txt", ".png", ".jpg", ".jpeg", ".doc", ".docx"}
MONTHS = {name.lower(): number for number, name in enumerate(("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"), 1)}
SECTION_LABELS = {name: name.replace("_", " ").title() for name in SECTIONS}
class InputMode(str, Enum): pasted_document_text="pasted_document_text"; situation_description="situation_description"
class State(str, Enum): active="active"; closed="closed"; archived="archived"
class Completion(str, Enum): incomplete="incomplete"; complete="complete"
class Priority(str, Enum): high="high"; medium="medium"; low="low"
class DraftType(str, Enum): reply="reply"; email="email"; appeal="appeal"; application="application"; formal_letter="formal_letter"
class CasePatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=120); input_mode: InputMode | None = None; source_text: str | None = Field(None, min_length=1, max_length=10000)
class DeadlineIn(BaseModel):
    label: str = Field(min_length=1, max_length=160); due_on: date; completion_state: Completion = Completion.incomplete
class DeadlinePatch(BaseModel):
    label: str | None = Field(None, min_length=1, max_length=160); due_on: date | None = None; completion_state: Completion | None = None
class ActionIn(BaseModel): description: str = Field(min_length=1, max_length=240); priority: Priority
class ActionPatch(BaseModel):
    description: str | None = Field(None, min_length=1, max_length=240); priority: Priority | None = None; is_completed: bool | None = None
class LifecycleIn(BaseModel): target_state: State; confirm: bool = False
class DraftIn(BaseModel): draft_type: DraftType; recipient_details: str | None = Field(None, max_length=300); purpose_details: str | None = Field(None, max_length=500); subject: str | None = Field(None, max_length=200)
class DraftPatch(BaseModel): draft_type: DraftType | None = None; current_text: str = Field(max_length=20000); recipient_details: str | None = Field(None, max_length=300); purpose_details: str | None = Field(None, max_length=500); subject: str = Field(max_length=200)
class DraftSave(DraftPatch): draft_type: DraftType

def now(): return datetime.now(timezone.utc).isoformat()
async def validate_attachment(attachment: UploadFile) -> bytes:
    """Validate and read a supported reference attachment within its size limit."""
    filename = attachment.filename or ""
    extension = PurePosixPath(filename).suffix.lower()
    content_type = (attachment.content_type or "").lower()
    if extension not in ALLOWED_ATTACHMENT_EXTENSIONS or content_type not in ALLOWED_ATTACHMENT_TYPES:
        raise HTTPException(415, "Unsupported attachment type. Use PDF, TXT, PNG, JPG, DOC, or DOCX.")
    data = await attachment.read(MAX_ATTACHMENT_BYTES + 1)
    if len(data) > MAX_ATTACHMENT_BYTES:
        raise HTTPException(413, "Attachment is too large. The maximum size is 10 MB.")
    if not data:
        raise HTTPException(422, "The attachment is empty.")
    return data
def iso(value): return value.isoformat() if hasattr(value, "isoformat") else value
def case_summary(c): return {"id": c.id, "title": c.title, "input_mode": c.input_mode, "lifecycle_state": c.lifecycle_state, "preceding_lifecycle_state": c.preceding_lifecycle_state, "archived_at": iso(c.archived_at), "is_plan_review_needed": c.is_plan_review_needed, "updated_at": iso(c.updated_at), "created_at": iso(c.created_at)}
def derived(d):
    if d.completion_state == "complete": return "complete"
    if d.due_on is None: return "relative"
    due_on = date.fromisoformat(d.due_on)
    today = date.today()
    return "overdue" if due_on < today else "due_today" if due_on == today else "upcoming"
def deadline_json(d): return {"id": d.id, "case_id": d.case_id, "label": d.label, "due_on": d.due_on, "display_date": d.relative_text or d.due_on, "completion_state": d.completion_state, "derived_state": derived(d), "deadline_kind": d.deadline_kind, "reference_date": d.reference_date, "relative_text": d.relative_text, "source_evidence": d.source_evidence, "created_at": iso(d.created_at), "updated_at": iso(d.updated_at)}
def action_json(a): return {"id": a.id, "case_id": a.case_id, "description": a.description, "priority": a.priority, "is_completed": a.is_completed, "evidence_type": a.evidence_type, "source_evidence": a.source_evidence, "created_at": iso(a.created_at), "updated_at": iso(a.updated_at)}
def draft_json(d, archived=False): return {"id": d.id, "case_id": d.case_id, "draft_type": d.draft_type, "recipient_details": d.recipient_details, "purpose_details": d.purpose_details, "subject": d.subject, "current_text": d.current_text, "is_case_archived": archived, "created_at": iso(d.created_at), "updated_at": iso(d.updated_at)}
def sort_actions(items): return sorted(items, key=lambda a: (a.is_completed, {"high": 0, "medium": 1, "low": 2}[a.priority], a.created_at, a.id))
def sentence_list(source): return [item.strip() for item in re.split(r"(?<=[.!?])\s+|\n+", source.strip()) if item.strip()]
def source_dates(source):
    results = []
    pattern = re.compile(r"\b(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\b", re.I)
    for sentence in sentence_list(source):
        for match in pattern.finditer(sentence):
            results.append({"due_on": date(int(match.group(3)), MONTHS[match.group(2).lower()], int(match.group(1))).isoformat(), "sentence": sentence})
    return results

def source_relative_deadlines(source):
    results = []
    pattern = re.compile(r"\bwithin\s+(\d+)\s+(days?|weeks?|hours?)\b|\bwithin\s+(two|three)\s+weeks?\b|\bbefore\s+the\s+end\s+of\s+the\s+month\b", re.I)
    for sentence in sentence_list(source):
        match = pattern.search(sentence)
        if not match: continue
        amount = match.group(1) or (14 if match.group(3) == "two" else 21 if match.group(3) == "three" else None)
        unit = (match.group(2) or "weeks") if amount else "month"
        reference = re.search(r"(?:notice|letter|decision)\s+(?:dated|from)\s+(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4})", sentence, re.I)
        reference_date = None
        due_on = None
        if reference:
            reference_date = date.fromisoformat(next(item["due_on"] for item in source_dates(reference.group(1)))) if source_dates(reference.group(1)) else None
            if reference_date and amount:
                due_on = reference_date + (timedelta(days=int(amount) * 7) if unit.startswith("week") else timedelta(hours=int(amount)) if unit.startswith("hour") else timedelta(days=int(amount)))
        display = f"Within {amount} {unit} of the notice" if amount else "Before the end of the month"
        results.append({"sentence": sentence, "relative_text": display, "due_on": due_on.isoformat() if due_on else None, "reference_date": reference_date.isoformat() if reference_date else None, "kind": "derived" if due_on else "relative"})
    return results
def source_has(sentence, *terms): return any(term in sentence.lower() for term in terms)
def deadline_label(sentence):
    match = re.search(r"(?:submit|provide|send|upload)\s+(?:(?:a|an|the)\s+)?((?:corrected|updated|new)\s+)?([a-z][a-z -]{2,60}?)(?:\s+before|\s+by|\s+on|\s+within|\.|$)", sentence, re.I)
    if not match: return "Complete the source-stated action"
    item = f"{match.group(1) or ''}{match.group(2)}".strip()
    return f"Submit {item}" if "submit" in sentence.lower() else f"{match.group(0).strip().rstrip('.')}"

def action_subject(sentence):
    match = re.search(r"(?:submit|provide|send|upload)\s+(.+?)(?=\s+(?:before|by|on|within)\b|\.|$)", sentence, re.I)
    if not match: return "required information"
    subject = match.group(1).strip()
    subject = re.sub(r"^(?:a|an|the)\s+", "", subject, flags=re.I)
    return subject.rstrip(".").strip()

def extract_evidence(source):
    sentences = sentence_list(source)
    dated = source_dates(source)
    relative = source_relative_deadlines(source)
    date_sentences = [item["sentence"] for item in dated]
    document_sentences = [s for s in sentences if re.search(r"\b(?:certificate|document|form|record|information|proof|identification)\b", s, re.I)]
    action_sentences = [s for s in sentences if re.search(r"\b(?:submit|provide|send|upload|correct|respond|apply|request)\b", s, re.I)]
    outcome_sentences = [s for s in sentences if re.search(r"\b(?:rejected|denied|declined|refused|not accepted|approved|accepted)\b", s, re.I)]
    subject = action_subject(action_sentences[-1]) if action_sentences else None
    date_text = date_sentences[-1] if date_sentences else None
    date_match = re.search(r"\b\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b", date_text or "", re.I)
    due_phrase = f" before {date_match.group(0)}" if date_match and re.search(r"\bbefore\b", date_text, re.I) else ""
    evidence = {
        "plain_language_explanation": (" ".join(outcome_sentences or sentences), "source_grounded" if sentences else "unresolved"),
        "important_dates_and_deadlines": (" ".join(date_sentences + [item["relative_text"] for item in relative]) if date_sentences or relative else MISSING, "source_grounded" if date_sentences or relative else "unresolved"),
        "required_documents_or_information": (f"The source identifies a {subject or 'document'} for submission." if document_sentences else MISSING, "source_grounded" if document_sentences else "unresolved"),
        "obligations_and_requirements": (f"The source states that the {subject or 'required information'} can be submitted{due_phrase}." if action_sentences else MISSING, "source_grounded" if action_sentences else "unresolved"),
        "recommended_next_steps": (f"Prepare and submit the {subject or 'required information'}{due_phrase}." if action_sentences else "No action is explicitly stated in the source.", "source_grounded" if action_sentences else "unresolved"),
        "potential_follow_up_actions": (f"Confirm where and how the {subject or 'required information'} should be submitted; this is a follow-up to confirm, not a fact stated by the source." if action_sentences else MISSING, "suggestion" if action_sentences else "unresolved"),
        "questions_to_ask": (f"Which {subject or 'information'} are required, and where and how should they be submitted?" if action_sentences else MISSING, "unresolved"),
        "uncertainties": (f"The source does not state which {subject or 'information'} are required or the submission location and process." if action_sentences else "The source does not state a required action, date, or outcome.", "unresolved"),
    }
    return evidence, dated, relative

def add_extraction(case, source, replace=False):
    evidence, dated, relative = extract_evidence(source)
    sentences = sentence_list(source)
    evidence_sentences = {
        "plain_language_explanation": next((s for s in sentences if re.search(r"\b(?:rejected|denied|declined|refused|not accepted|approved|accepted)\b", s, re.I)), None),
        "important_dates_and_deadlines": next((item["sentence"] for item in dated), next((item["sentence"] for item in relative), None)),
        "required_documents_or_information": next((s for s in sentences if re.search(r"\b(?:certificate|document|form|record|information|proof|identification)\b", s, re.I)), None),
        "obligations_and_requirements": next((s for s in sentences if re.search(r"\b(?:submit|provide|send|upload|correct|respond|apply|request)\b", s, re.I)), None),
        "recommended_next_steps": next((s for s in sentences if re.search(r"\b(?:submit|provide|send|upload|correct|respond|apply|request)\b", s, re.I)), None),
    }
    existing_sections = {section.section_name: section for section in case.sections} if replace else {}
    for name, (text, evidence_type) in evidence.items():
        section = existing_sections.get(name)
        if section:
            section.content = text
            section.is_uncertain = evidence_type == "unresolved"
            section.evidence_type = evidence_type
            section.source_evidence = evidence_sentences.get(name) if evidence_type == "source_grounded" else None
            section.uncertainty_explanation = "This information is not stated in the supplied source." if evidence_type == "unresolved" else None
        else:
            case.sections.append(ActionDeskSection(section_name=name, content=text, is_uncertain=evidence_type == "unresolved", evidence_type=evidence_type, source_evidence=evidence_sentences.get(name) if evidence_type == "source_grounded" else None, uncertainty_explanation="This information is not stated in the supplied source." if evidence_type == "unresolved" else None))
    existing = {(deadline.due_on, deadline.label) for deadline in case.deadlines}
    for item in dated:
        if re.search(r"\b(by|before|due|deadline|no later than)\b", item["sentence"], re.I):
            label = deadline_label(item["sentence"])
            if (item["due_on"], label) not in existing:
                case.deadlines.append(Deadline(label=label, due_on=item["due_on"], completion_state="incomplete", derived_state="upcoming", source_evidence=item["sentence"]))
    for item in relative:
        label = f"{action_subject(item['sentence']).capitalize()}" if re.search(r"\b(?:submit|provide|send|upload)\b", item["sentence"], re.I) else item["relative_text"]
        existing_relative = {(deadline.label, deadline.source_evidence) for deadline in case.deadlines}
        if (label, item["sentence"]) not in existing_relative:
            case.deadlines.append(Deadline(label=label, due_on=item["due_on"], relative_text=item["relative_text"], completion_state="incomplete", derived_state="relative" if not item["due_on"] else "upcoming", source_evidence=item["sentence"], deadline_kind=item["kind"], reference_date=item["reference_date"]))
    action_sentences = [s for s in sentence_list(source) if re.search(r"\b(?:submit|provide|send|upload|correct|respond|apply|request)\b", s, re.I)]
    if action_sentences and not any(action.evidence_type == "source_suggestion" for action in case.actions):
        case.actions.append(Action(case_id=case.id, description=f"Prepare and submit the {action_subject(action_sentences[-1])}.", priority="medium", evidence_type="source_suggestion", source_evidence=action_sentences[-1]))

def ensure_extraction(case):
    _, dates, relative = extract_evidence(case.source_text)
    source_facts = sum(section.evidence_type == "source_grounded" for section in case.sections)
    has_source_deadline = bool(relative) or any(re.search(r"\b(by|before|due|deadline|no later than)\b", item["sentence"], re.I) for item in dates)
    stored_source_deadline = any(deadline.source_evidence for deadline in case.deadlines)
    has_source_suggestion = any(action.evidence_type == "source_suggestion" for action in case.actions)
    source_has_action = bool(re.search(r"\b(?:submit|provide|send|upload|correct|respond|apply|request)\b", case.source_text, re.I))
    missing_section_evidence = any(section.evidence_type == "source_grounded" and not section.source_evidence for section in case.sections)
    stored_relative = any(deadline.source_evidence and deadline.deadline_kind in ("relative", "derived") for deadline in case.deadlines)
    stale = len(case.sections) != len(SECTIONS) or source_facts == 0 or missing_section_evidence or (has_source_deadline and not stored_source_deadline) or (relative and not stored_relative) or (source_has_action and not has_source_suggestion)
    if stale:
        add_extraction(case, case.source_text, replace=True)
    return stale
async def get_case(session, case_id):
    result = await session.execute(select(Case).options(selectinload(Case.attachment), selectinload(Case.sections), selectinload(Case.deadlines), selectinload(Case.actions), selectinload(Case.drafts)).where(Case.id == case_id))
    case = result.scalar_one_or_none()
    if not case: raise HTTPException(404, "Case not found")
    return case
def editable(case):
    if case.lifecycle_state == "archived": raise HTTPException(409, "Archived cases are read-only; restore the case before editing.")
def section_data(case):
    by_name = {s.section_name: s for s in case.sections}
    return [{"id": by_name[n].id if n in by_name else None, "case_id": case.id, "section_name": n, "label": SECTION_LABELS[n], "content": by_name[n].content if n in by_name else MISSING, "is_uncertain": by_name[n].is_uncertain if n in by_name else True, "evidence_type": by_name[n].evidence_type if n in by_name else "unresolved", "source_evidence": by_name[n].source_evidence if n in by_name else None, "uncertainty_explanation": by_name[n].uncertainty_explanation if n in by_name else "This information is not stated in the supplied source."} for n in SECTIONS]
async def detail(session, case):
    if ensure_extraction(case):
        await session.commit()
        await session.refresh(case)
        result = await session.execute(select(Case).options(selectinload(Case.attachment), selectinload(Case.sections), selectinload(Case.deadlines), selectinload(Case.actions), selectinload(Case.drafts)).where(Case.id == case.id))
        case = result.scalar_one()
    actions = sort_actions(case.actions); complete = sum(a.is_completed for a in actions); total = len(actions)
    attachment = {"id": case.attachment.id, "case_id": case.id, "original_file_name": case.attachment.original_file_name, "media_type": case.attachment.media_type, "created_at": iso(case.attachment.created_at)} if case.attachment else None
    return {**case_summary(case), "source_text": case.source_text, "attachment": attachment, "sections": section_data(case), "deadlines": sorted([deadline_json(d) for d in case.deadlines], key=lambda d: (d["due_on"] is None, d["due_on"] or "", d["created_at"])), "actions": [action_json(a) for a in actions], "action_progress": {"completed": complete, "total": total, "percentage": round(complete / total * 100) if total else None, "display": f"{complete} of {total} actions complete" + (f" ({round(complete / total * 100)}%)" if total else "")}, "drafts": [draft_json(d, case.lifecycle_state == "archived") for d in case.drafts]}

@app.get("/api/dashboard")
async def dashboard(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(Case).options(selectinload(Case.deadlines), selectinload(Case.actions)))
    cases = list(result.scalars()); active = [c for c in cases if c.lifecycle_state == "active"]; today = date.today(); end = today + timedelta(days=6)
    upcoming = [{**deadline_json(d), "case_title": c.title} for c in active for d in c.deadlines if d.completion_state == "incomplete" and d.due_on is not None and today.isoformat() <= d.due_on <= end.isoformat()]
    upcoming.sort(key=lambda d: (d["due_on"], d["created_at"])); pending = [{**action_json(a), "case_title": c.title} for c in active for a in c.actions if not a.is_completed]
    pending.sort(key=lambda a: next(c.updated_at for c in active if c.id == a["case_id"]), reverse=True)
    return {"dashboard": {"today": today.isoformat(), "active_cases": [case_summary(c) for c in sorted(active, key=lambda c: c.updated_at, reverse=True)], "upcoming_deadlines": upcoming, "incomplete_actions": pending, "recent_cases": [case_summary(c) for c in sorted([c for c in cases if c.lifecycle_state != "archived"], key=lambda c: c.updated_at, reverse=True)[:5]]}}

@app.get("/api/cases")
async def list_cases(lifecycle_state: State | None = None, sort: str | None = None, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0), session: AsyncSession = Depends(get_session)):
    query = select(Case); query = query.where(Case.lifecycle_state == lifecycle_state.value) if lifecycle_state else query.where(Case.lifecycle_state != "archived"); query = query.order_by(Case.archived_at.desc() if sort == "archived_desc" else Case.updated_at.desc())
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    cases = list((await session.execute(query.offset(offset).limit(limit))).scalars())
    return {"result": {"items": [case_summary(c) for c in cases], "total": total, "limit": limit, "offset": offset}}

@app.post("/api/cases", status_code=201)
async def create_case(title: str = Form(...), input_mode: InputMode = Form(...), source_text: str = Form(...), attachment: UploadFile | None = File(None), session: AsyncSession = Depends(get_session)):
    title, source_text = title.strip(), source_text.strip()
    if not title or len(title) > 120 or not source_text or len(source_text) > 10000: raise HTTPException(422, "Title and source text must contain valid visible characters.")
    attachment_data = await validate_attachment(attachment) if attachment and attachment.filename else None
    case = Case(title=title, input_mode=input_mode.value, source_text=source_text); add_extraction(case, source_text); session.add(case); await session.flush()
    if attachment_data is not None:
        session.add(CaseAttachment(case_id=case.id, original_file_name=attachment.filename, media_type=attachment.content_type, file_data=attachment_data))
    await session.commit(); return {"case": await detail(session, await get_case(session, case.id))}

@app.get("/api/cases/{case_id}")
async def get_case_detail(case_id: int, session: AsyncSession = Depends(get_session)): return {"case": await detail(session, await get_case(session, case_id))}

@app.patch("/api/cases/{case_id}")
async def update_case(case_id: int, payload: CasePatch, session: AsyncSession = Depends(get_session)):
    case = await get_case(session, case_id); editable(case); changed_source = payload.source_text is not None or payload.input_mode is not None
    for key, value in payload.model_dump(exclude_unset=True).items(): setattr(case, key, value.value if isinstance(value, Enum) else value.strip() if isinstance(value, str) else value)
    if payload.source_text is not None:
        case.sections.clear()
        case.deadlines.clear()
        add_extraction(case, case.source_text, replace=True)
    if changed_source: case.is_plan_review_needed = True
    case.updated_at = now(); await session.commit(); return {"case": case_summary(case) | {"source_text": case.source_text}}

@app.post("/api/cases/{case_id}/dismiss-plan-review")
async def dismiss_review(case_id: int, session: AsyncSession = Depends(get_session)):
    case = await get_case(session, case_id); editable(case); case.is_plan_review_needed = False; case.updated_at = now(); await session.commit(); return {"result": {"case_id": case.id, "is_plan_review_needed": False, "updated_at": iso(case.updated_at)}}

@app.patch("/api/cases/{case_id}/lifecycle")
async def lifecycle(case_id: int, payload: LifecycleIn, session: AsyncSession = Depends(get_session)):
    case = await get_case(session, case_id); target = payload.target_state.value
    if target == "archived":
        if case.lifecycle_state not in ("active", "closed") or not payload.confirm: raise HTTPException(409, "Archiving requires confirmation from an active or closed case.")
        case.preceding_lifecycle_state, case.lifecycle_state, case.archived_at = case.lifecycle_state, "archived", now()
    elif (case.lifecycle_state, target) not in (("active", "closed"), ("closed", "active")): raise HTTPException(409, "That lifecycle transition is not permitted.")
    else: case.lifecycle_state = target
    case.updated_at = now(); await session.commit(); return {"case": case_summary(case)}

@app.post("/api/cases/{case_id}/restore")
async def restore(case_id: int, session: AsyncSession = Depends(get_session)):
    case = await get_case(session, case_id)
    if case.lifecycle_state != "archived": raise HTTPException(409, "Only archived cases can be restored.")
    case.lifecycle_state, case.preceding_lifecycle_state, case.archived_at, case.updated_at = case.preceding_lifecycle_state or "active", None, None, now(); await session.commit(); return {"case": case_summary(case)}

@app.put("/api/cases/{case_id}/attachment")
async def put_attachment(case_id: int, attachment: UploadFile = File(...), session: AsyncSession = Depends(get_session)):
    case = await get_case(session, case_id); editable(case); data = await validate_attachment(attachment)
    if case.attachment: case.attachment.original_file_name, case.attachment.media_type, case.attachment.file_data = attachment.filename, attachment.content_type, data
    else: session.add(CaseAttachment(case_id=case.id, original_file_name=attachment.filename, media_type=attachment.content_type, file_data=data))
    await session.commit(); case = await get_case(session, case_id); return {"attachment": {"id": case.attachment.id, "case_id": case.id, "original_file_name": case.attachment.original_file_name, "media_type": case.attachment.media_type, "created_at": iso(case.attachment.created_at)}}

@app.get("/api/cases/{case_id}/attachment")
async def get_attachment(case_id: int, session: AsyncSession = Depends(get_session)):
    case = await get_case(session, case_id)
    if not case.attachment: raise HTTPException(404, "Attachment not found")
    return StreamingResponse(iter([case.attachment.file_data or b""]), media_type=case.attachment.media_type or "application/octet-stream", headers={"Content-Disposition": f'attachment; filename="{case.attachment.original_file_name}"'})

@app.delete("/api/cases/{case_id}/attachment", status_code=204)
async def delete_attachment(case_id: int, session: AsyncSession = Depends(get_session)):
    case = await get_case(session, case_id); editable(case)
    if case.attachment: await session.delete(case.attachment); await session.commit()
    return Response(status_code=204)

async def parent_for(session, model, item_id):
    item = await session.get(model, item_id)
    if not item: raise HTTPException(404, "Record not found")
    case = await get_case(session, item.case_id); editable(case); return item, case
@app.post("/api/cases/{case_id}/deadlines", status_code=201)
async def create_deadline(case_id: int, payload: DeadlineIn, session: AsyncSession = Depends(get_session)):
    case = await get_case(session, case_id); editable(case); item = Deadline(case_id=case.id, label=payload.label.strip(), due_on=payload.due_on.isoformat(), completion_state=payload.completion_state.value, derived_state="upcoming"); session.add(item); await session.commit(); await session.refresh(item); return {"deadline": deadline_json(item)}
@app.patch("/api/deadlines/{deadline_id}")
async def update_deadline(deadline_id: int, payload: DeadlinePatch, session: AsyncSession = Depends(get_session)):
    item, _ = await parent_for(session, Deadline, deadline_id)
    for key, value in payload.model_dump(exclude_unset=True).items(): setattr(item, key, value.isoformat() if isinstance(value, date) else value.value if isinstance(value, Enum) else value.strip() if isinstance(value, str) else value)
    await session.commit(); return {"deadline": deadline_json(item)}
@app.delete("/api/deadlines/{deadline_id}", status_code=204)
async def delete_deadline(deadline_id: int, session: AsyncSession = Depends(get_session)):
    item, _ = await parent_for(session, Deadline, deadline_id); await session.delete(item); await session.commit(); return Response(status_code=204)
@app.post("/api/cases/{case_id}/actions", status_code=201)
async def create_action(case_id: int, payload: ActionIn, session: AsyncSession = Depends(get_session)):
    case = await get_case(session, case_id); editable(case); item = Action(case_id=case.id, description=payload.description.strip(), priority=payload.priority.value, evidence_type="user_entered"); session.add(item); await session.commit(); await session.refresh(item); return {"action": action_json(item)}
@app.patch("/api/actions/{action_id}")
async def update_action(action_id: int, payload: ActionPatch, session: AsyncSession = Depends(get_session)):
    item, _ = await parent_for(session, Action, action_id)
    for key, value in payload.model_dump(exclude_unset=True).items(): setattr(item, key, value.value if isinstance(value, Enum) else value.strip() if isinstance(value, str) else value)
    await session.commit(); return {"action": action_json(item)}
@app.delete("/api/actions/{action_id}", status_code=204)
async def delete_action(action_id: int, session: AsyncSession = Depends(get_session)):
    item, _ = await parent_for(session, Action, action_id); await session.delete(item); await session.commit(); return Response(status_code=204)

def compose_draft(case, payload):
    extracted, _, _ = extract_evidence(case.source_text)
    facts = [text for name, (text, provenance) in extracted.items() if provenance == "source_grounded" and name in ("plain_language_explanation", "important_dates_and_deadlines", "required_documents_or_information")]
    purpose = payload.purpose_details or "[Purpose of correspondence]"
    recipient = payload.recipient_details or "[Organization or recipient name]"
    action_sentences = [s for s in sentence_list(case.source_text) if re.search(r"\b(?:submit|provide|send|upload)\b", s, re.I)]
    subject = action_subject(action_sentences[-1]) if action_sentences else "required information"
    body = "\n\n".join(facts)
    body += f"\n\nPlease confirm which {subject} are required and where and how they should be submitted."
    body += "\n\nPurpose: " + purpose
    body += "\n\nSincerely,\n[Your name]\n[Application ID, if applicable]"
    return {"id": None, "case_id": case.id, "draft_type": payload.draft_type.value, "recipient_details": recipient, "purpose_details": purpose, "subject": payload.subject or f"[Subject: {case.title}]", "current_text": body, "is_case_archived": False, "created_at": None, "updated_at": now()}

@app.post("/api/cases/{case_id}/drafts/generate")
async def generate_draft(case_id: int, payload: DraftIn, session: AsyncSession = Depends(get_session)):
    case = await get_case(session, case_id); editable(case)
    return {"draft": compose_draft(case, payload)}
@app.post("/api/cases/{case_id}/drafts", status_code=201)
async def save_draft(case_id: int, payload: DraftSave, session: AsyncSession = Depends(get_session)):
    case = await get_case(session, case_id); editable(case)
    result = await session.execute(select(Draft).where(Draft.case_id == case.id).order_by(Draft.updated_at.desc()).limit(1))
    item = result.scalar_one_or_none()
    if item:
        item.draft_type, item.recipient_details, item.purpose_details = payload.draft_type.value, payload.recipient_details, payload.purpose_details
        item.subject, item.current_text, item.updated_at = payload.subject, payload.current_text, now()
    else:
        item = Draft(case_id=case.id, draft_type=payload.draft_type.value, recipient_details=payload.recipient_details, purpose_details=payload.purpose_details, subject=payload.subject, current_text=payload.current_text)
        session.add(item)
    await session.commit(); await session.refresh(item); return {"draft": draft_json(item)}
@app.get("/api/drafts/{draft_id}")
async def get_draft(draft_id: int, session: AsyncSession = Depends(get_session)):
    item = await session.get(Draft, draft_id)
    if not item: raise HTTPException(404, "Draft not found")
    case = await get_case(session, item.case_id); return {"draft": draft_json(item, case.lifecycle_state == "archived")}
@app.patch("/api/drafts/{draft_id}")
async def update_draft(draft_id: int, payload: DraftPatch, session: AsyncSession = Depends(get_session)):
    item = await session.get(Draft, draft_id)
    if not item: raise HTTPException(404, "Draft not found")
    case = await get_case(session, item.case_id); editable(case); item.draft_type = payload.draft_type.value if payload.draft_type else item.draft_type; item.current_text, item.recipient_details, item.purpose_details, item.subject, item.updated_at = payload.current_text, payload.recipient_details, payload.purpose_details, payload.subject, now(); await session.commit(); return {"draft": draft_json(item)}
