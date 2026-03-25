from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from app.db.mongo import mongo
from app.models.meeting import AskRequest, AskResponse, MeetingListItem, MeetingOut
from app.models.task import TaskOut
from app.services.llm import extract_action_items, extract_key_points, rag_answer, summarize
from app.services.sentiment import simple_sentiment
from app.services.transcription import transcriber
from app.services.vector_store import query as vs_query
from app.services.vector_store import upsert_transcript
from app.utils.ids import oid, oid_str

router = APIRouter(prefix="/meetings", tags=["meetings"])


@router.post("", response_model=MeetingOut)
async def upload_meeting(
    audio: UploadFile = File(...),
    title: str | None = Form(default=None),
    participants: str | None = Form(default=None),
) -> MeetingOut:
    if mongo.db is None:
        raise RuntimeError("Mongo not initialized")

    audio_bytes = await audio.read()
    transcript = transcriber.transcribe_bytes(audio_bytes, suffix=_safe_suffix(audio.filename))
    if not transcript:
        raise HTTPException(status_code=400, detail="Failed to transcribe audio")

    participants_list = _parse_csv(participants)
    created_at = datetime.now(timezone.utc)
    meeting_doc: dict[str, Any] = {
        "title": title or (audio.filename or "Untitled meeting"),
        "participants": participants_list,
        "audio_filename": audio.filename,
        "transcript_text": transcript,
        "summary": None,
        "key_points": [],
        "sentiment": simple_sentiment(transcript),
        "action_items": [],
        "created_at": created_at,
    }
    ins = await mongo.db.meetings.insert_one(meeting_doc)
    meeting_id = oid_str(ins.inserted_id)

    try:
        chunks = upsert_transcript(meeting_id, transcript)
    except Exception:
        chunks = 0

    try:
        meeting_doc["summary"] = await summarize(transcript)
        meeting_doc["key_points"] = await extract_key_points(transcript)
        items = await extract_action_items(transcript)
    except Exception:
        items = []

    meeting_doc["action_items"] = [
        {"title": (x.get("title") or "").strip(), "owner": x.get("owner"), "due_date": x.get("due_date"), "status": "open"}
        for x in items
        if (x.get("title") or "").strip()
    ]

    await mongo.db.meetings.update_one(
        {"_id": oid(meeting_id)},
        {"$set": {"summary": meeting_doc["summary"], "key_points": meeting_doc["key_points"], "action_items": meeting_doc["action_items"]}},
    )

    if meeting_doc["action_items"]:
        await mongo.db.tasks.insert_many(
            [
                {
                    "meeting_id": meeting_id,
                    "title": ai["title"],
                    "assignee": ai.get("owner"),
                    "due_date": ai.get("due_date"),
                    "status": "open",
                    "created_at": created_at,
                }
                for ai in meeting_doc["action_items"]
            ]
        )

    return MeetingOut(
        id=meeting_id,
        title=meeting_doc["title"],
        participants=participants_list,
        audio_filename=meeting_doc["audio_filename"],
        transcript_text=transcript,
        summary=meeting_doc["summary"],
        key_points=meeting_doc["key_points"],
        sentiment=meeting_doc["sentiment"],
        action_items=meeting_doc["action_items"],
        created_at=created_at,
    )


@router.get("", response_model=list[MeetingListItem])
async def list_meetings(limit: int = 10000) -> list[MeetingListItem]:
    if mongo.db is None:
        raise RuntimeError("Mongo not initialized")
    cur = mongo.db.meetings.find({}, {"title": 1, "participants": 1, "created_at": 1}).sort("created_at", -1).limit(min(limit, 10000))
    out: list[MeetingListItem] = []
    async for doc in cur:
        out.append(
            MeetingListItem(
                id=oid_str(doc["_id"]),
                title=doc.get("title"),
                participants=doc.get("participants", []),
                created_at=doc.get("created_at"),
            )
        )
    return out


@router.get("/{meeting_id}", response_model=MeetingOut)
async def get_meeting(meeting_id: str) -> MeetingOut:
    if mongo.db is None:
        raise RuntimeError("Mongo not initialized")
    doc = await mongo.db.meetings.find_one({"_id": oid(meeting_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return MeetingOut(
        id=oid_str(doc["_id"]),
        title=doc.get("title"),
        participants=doc.get("participants", []),
        audio_filename=doc.get("audio_filename"),
        transcript_text=doc.get("transcript_text", ""),
        summary=doc.get("summary"),
        key_points=doc.get("key_points", []),
        sentiment=doc.get("sentiment"),
        action_items=doc.get("action_items", []),
        created_at=doc.get("created_at"),
    )


@router.get("/{meeting_id}/tasks", response_model=list[TaskOut])
async def get_meeting_tasks(meeting_id: str) -> list[TaskOut]:
    if mongo.db is None:
        raise RuntimeError("Mongo not initialized")
    cur = mongo.db.tasks.find({"meeting_id": meeting_id}).sort("created_at", -1)
    out: list[TaskOut] = []
    async for doc in cur:
        out.append(
            TaskOut(
                id=oid_str(doc["_id"]),
                meeting_id=doc["meeting_id"],
                title=doc["title"],
                assignee=doc.get("assignee"),
                due_date=doc.get("due_date"),
                status=doc.get("status", "open"),
                created_at=doc.get("created_at"),
            )
        )
    return out


@router.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest) -> AskResponse:
    chunks = vs_query(req.question, top_k=req.top_k)
    answer = await rag_answer(req.question, chunks)
    return AskResponse(answer=answer, sources=chunks)


def _parse_csv(s: str | None) -> list[str]:
    if not s:
        return []
    return [x.strip() for x in s.split(",") if x.strip()]


def _safe_suffix(filename: str | None) -> str:
    if not filename or "." not in filename:
        return ".mp3"
    suf = "." + filename.split(".")[-1].lower()
    if suf in {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".webm"}:
        return suf
    return ".mp3"

