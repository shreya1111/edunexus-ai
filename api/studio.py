import hashlib
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

import db
from auth import DB, MODE, Actor, course, get, instructor, limit, one, require, rows
from context_selection import select_context
from db import Chunk, Material, Option, Question, Quiz, Revision, Snapshot
from demo import Demo
from provider import (
    Choice,
    Difficulty,
    Draft,
    Gemini,
    Provider,
    Strict,
    configuration,
    normalize,
    sensitive,
    structurally_valid,
    valid,
)

router = APIRouter(prefix="/api")
provider: Provider = Demo() if MODE == "demo" else Gemini()
DEMO_DAILY_LIMIT = 50


def reserve_demo_request():
    """Charge one outbound call in an independent, atomic transaction."""
    usage = db.DemoUsage
    day = db.now().date()
    charge = (
        insert(usage)
        .values(day=day, requests=1)
        .on_conflict_do_update(
            index_elements=[usage.day],
            set_={"requests": usage.requests + 1},
            where=usage.requests < DEMO_DAILY_LIMIT,
        )
        .returning(usage.requests)
    )
    with db.Session.begin() as s:
        if s.scalar(charge) is None:
            raise HTTPException(
                429,
                f"The shared demo has used its {DEMO_DAILY_LIMIT} Gemini requests today. Try again after midnight UTC.",
            )


def provider_for(u) -> Provider:
    if MODE == "gemini" and u.email == "instructor@demo.test":
        return Gemini(before_request=reserve_demo_request)
    return provider


class QuizInput(Strict):
    title: str = Field(min_length=2, max_length=120)
    minutes: int = Field(ge=1, le=120)


class Selection(Strict):
    materials: list[str] = Field(min_length=1, max_length=12)


class Generate(Selection):
    revision: str | None = None
    count: int = Field(ge=1, le=10)
    difficulty: Difficulty
    replace: str | None = None


class Publish(Strict):
    revisions: list[str] = Field(min_length=1, max_length=100)


class Edit(Draft):
    revision: str


class Version(Strict):
    revision: str


class Review(Draft):
    id: str
    revision: str
    approved: bool
    verification: str
    feedback: str
    passage: str
    source: str
    location: str


class Studio(BaseModel):
    id: str
    title: str
    minutes: int
    version: int
    questions: list[Review]


def active(s, q):
    return one(s, Revision, question=q.id, version=q.version)


def choices(s, r):
    return s.scalars(
        select(Option).filter_by(revision=r.id).order_by(Option.letter)
    ).all()


def fingerprint(revision, item, passage):
    fields = item.model_dump(include=set(Draft.model_fields))
    fields["options"].sort(key=lambda o: o["id"])
    data = json.dumps([revision, fields, passage], sort_keys=True)
    return hashlib.sha256(data.encode()).hexdigest()


def review(s, q):
    r = active(s, q)
    chunk = get(s, Chunk, r.chunk)
    item = Review(
        verification=r.verification or "pending",
        feedback=r.feedback or "",
        id=q.id,
        revision=r.id,
        stem=r.stem,
        explanation=r.explanation,
        correctOptionId=r.correct,
        quote=r.quote,
        difficulty=r.difficulty,
        chunkId=r.chunk,
        passage=chunk.text,
        source=get(s, Material, chunk.material).name,
        location=chunk.location,
        approved=r.approved,
        options=[Choice(id=o.letter, text=o.text) for o in choices(s, r)],
    )

    if (
        not r.verification
        or r.evidence != fingerprint(r.id, item, chunk.text)
        or r.verification in ("demo", "gemini")
        and r.verification != MODE
    ):
        item.verification = "pending"
        item.feedback = "Source or review changed. Save again to verify this revision."
    if item.verification != MODE:
        item.approved = False
    return item


def drafts(s, quiz):
    return [review(s, q) for q in rows(s, Question, quiz=quiz.id, rejected=False)]


def owned(s, u, id, lock=True):
    instructor(u)
    quiz = get(s, Quiz, id, lock)
    course(s, u, quiz.course, lock=lock)
    return quiz


def save(s, quiz, item, q=None, status=None, feedback=""):
    if q is None:
        q = Question(quiz=quiz.id, version=0)
        s.add(q)
    q.version += 1
    s.flush()
    r = Revision(
        verification=status or MODE,
        feedback=feedback,
        question=q.id,
        version=q.version,
        stem=item.stem,
        quote=item.quote,
        chunk=item.chunkId,
        correct=item.correctOptionId,
        explanation=item.explanation,
        difficulty=item.difficulty,
    )
    s.add(r)
    s.flush()
    r.evidence = fingerprint(r.id, item, get(s, Chunk, r.chunk).text)
    s.add_all([Option(revision=r.id, letter=o.id, text=o.text) for o in item.options])
    return q.id


@router.post("/courses/{id}/quizzes")
def create_quiz(id: str, body: QuizInput, u: Actor, s: DB):
    instructor(u)
    course(s, u, id, lock=True)
    quiz = Quiz(course=id, **body.model_dump())
    s.add(quiz)
    s.commit()
    return {"id": quiz.id}


@router.get("/quizzes/{id}/studio")
def studio(id: str, u: Actor, s: DB) -> Studio:
    quiz = owned(s, u, id, False)
    return Studio(
        id=id,
        title=quiz.title,
        minutes=quiz.minutes,
        version=quiz.version,
        questions=drafts(s, quiz),
    )


@router.get("/provider")
def readiness(u: Actor):
    instructor(u)
    return {
        "mode": MODE,
        "liveVerified": False,
        **(configuration() if MODE == "gemini" else {"configured": True}),
    }


@router.get("/sampling")
def fixture(u: Actor):
    instructor(u)
    return FileResponse(
        Path(__file__).resolve().parent.parent / "fixtures" / "Sampling.docx",
        filename="Sampling.docx",
    )


def used_examples(s, quiz):
    # A replacement or rejection must not recycle a consumed fixture.
    return list(
        s.scalars(
            select(Revision.stem)
            .join(Question, Question.id == Revision.question)
            .where(Question.quiz == quiz.id, Revision.verification == "demo")
            .distinct()
        )
    )


@router.post("/quizzes/{id}/coverage")
def coverage(id: str, body: Selection, u: Actor, s: DB):
    quiz = owned(s, u, id, False)
    sources, rows = select_context(s, quiz.course, body.materials)
    remaining = None
    if MODE == "demo":
        remaining = len(
            Demo().generate(sources, 6, "Easy", used_examples(s, quiz)).questions
        )
    return {"coverage": rows, "remaining": remaining}


def replacement(s, id, body):
    if body.replace is None and body.revision is None:
        return None
    old = one(s, Question, id=body.replace, quiz=id, rejected=False)
    require(
        old and body.count == 1 and active(s, old).id == body.revision,
        "Draft changed. Refresh to continue.",
        409,
    )
    return old


@router.post("/quizzes/{id}/generate")
def generate(id: str, body: Generate, u: Actor, s: DB):
    quiz = owned(s, u, id, False)
    replacement(s, id, body)
    sources, _ = select_context(s, quiz.course, body.materials)
    require(
        sources, "No eligible text. Check for sensitive fields or empty pages.", 422
    )
    if MODE == "demo":
        avoid = used_examples(s, quiz)
        remaining = len(Demo().generate(sources, 6, "Easy", avoid).questions)
        require(
            Demo().generate(sources, 1, "Easy", []).questions,
            "No matching examples. Upload Sampling.docx or configure Gemini on the server.",
            422,
        )
        require(
            remaining >= body.count,
            f"{remaining} unused demo examples. Lower the count or start another quiz with Sampling.docx.",
            422,
        )
    else:
        avoid = [
            r.stem
            for r in drafts(s, quiz)
            if r.chunkId in sources and not sensitive(r.stem)
        ][:100]
    limit(("generation", u.id), 12 if MODE == "gemini" else 30)
    backend = provider_for(u)
    s.commit()
    s.expire_all()
    try:
        batch = backend.generate(dict(sources), body.count, body.difficulty, avoid)
    except HTTPException as exc:
        if exc.status_code in (503, 504) and not exc.detail.startswith("Set "):
            exc.headers = {"Retry-After": "5"}
        raise
    quiz = owned(s, u, id)
    old = replacement(s, id, body)
    current, _ = select_context(s, quiz.course, body.materials)
    require(current == sources, "Sources changed. Refresh to continue.", 409)
    seen = {normalize(r.stem) for r in drafts(s, quiz)}
    if MODE == "demo":
        seen.update(normalize(stem) for stem in used_examples(s, quiz))
    added = []
    for item in batch.questions[: body.count]:
        if (
            item.difficulty != body.difficulty
            or normalize(item.stem) in seen
            or not valid(item, current)
        ):
            continue
        if MODE == "demo" and not Demo().verify(item):
            continue
        seen.add(normalize(item.stem))
        added.append(save(s, quiz, item, old))
    generated = (
        batch._generated if batch._generated is not None else len(batch.questions)
    )
    require(
        added,
        f"No new supported questions ({generated} generated, 0 accepted). Choose more evidence or fewer questions.",
        422,
    )
    s.commit()
    return {"ids": added, "generated": generated}


def checked(s, u, id, revision, lock=True):
    q = get(s, Question, id)
    quiz = owned(s, u, q.quiz, lock)
    s.refresh(q)
    r = active(s, q)
    require(
        not q.rejected and r.id == revision, "Draft changed. Refresh to continue.", 409
    )
    return quiz, q, r


@router.patch("/questions/{id}")
def edit(id: str, body: Edit, u: Actor, s: DB):
    quiz, q, r = checked(s, u, id, body.revision, False)
    require(
        body.chunkId == r.chunk
        and structurally_valid(body, {r.chunk: get(s, Chunk, r.chunk).text}),
        "Use four distinct choices, one exact answer in the quote, and source terms in the prompt and explanation.",
        422,
    )
    passage = get(s, Chunk, r.chunk).text
    if MODE == "gemini":
        limit(("generation", u.id), 12)
    backend = provider_for(u)
    s.commit()
    s.expire_all()
    status = MODE
    feedback = ""
    try:
        if not valid(body, {body.chunkId: passage}) or not backend.verify(body):
            status = "failed"
            feedback = (
                "Use the original Sampling choices and explanation. Try a supported stem from the example."
                if MODE == "demo"
                else "Check the premise, units, distractors and explanation against the quote. Save to review again."
            )
    except HTTPException as exc:
        status = "unavailable"
        feedback = exc.detail
    quiz, q, r = checked(s, u, id, body.revision)
    chunk = get(s, Chunk, r.chunk)
    require(
        chunk.text == passage
        and get(s, Material, chunk.material).course == quiz.course,
        "Source changed. Refresh to continue.",
        409,
    )
    require(
        all(
            x.id == id or normalize(x.stem) != normalize(body.stem)
            for x in drafts(s, quiz)
        ),
        "Duplicate question.",
        422,
    )
    save(s, quiz, body, q, status, feedback)
    s.commit()
    return {"id": id}


@router.post("/questions/{id}/approve")
def approve(id: str, body: Version, u: Actor, s: DB):
    _, q, r = checked(s, u, id, body.revision)
    item = review(s, q)
    require(
        item.verification == MODE and valid(item, {r.chunk: item.passage}),
        "Source no longer supports this question.",
        409,
    )
    r.approved = True
    s.commit()
    return {"id": id}


@router.post("/questions/{id}/reject")
def reject(id: str, body: Version, u: Actor, s: DB):
    _, q, r = checked(s, u, id, body.revision)
    r.approved = False
    q.rejected = True
    s.commit()
    return {"id": id}


@router.post("/quizzes/{id}/publish")
def publish(id: str, body: Publish, u: Actor, s: DB):
    quiz = owned(s, u, id)
    items = []
    for q in rows(s, Question, quiz=id, rejected=False):
        r = active(s, q)
        if r.id not in body.revisions:
            continue
        item = review(s, q)
        require(
            item.approved and valid(item, {r.chunk: item.passage}),
            "Approve every selected revision first.",
            409,
        )
        opts = choices(s, r)
        items.append(
            {
                "id": q.id,
                "revision": r.id,
                "stem": r.stem,
                "options": [{"id": o.id, "text": o.text} for o in opts],
                "key": next(o.id for o in opts if o.letter == r.correct),
            }
        )
    require(
        len(items) == len(body.revisions),
        "Only current approved revisions can be published.",
        409,
    )
    quiz.version += 1
    s.add(Snapshot(quiz=id, version=quiz.version, items=items))
    s.commit()
    return {"version": quiz.version}
