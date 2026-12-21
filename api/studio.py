import re

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from auth import DB, MODE, Actor, course, get, instructor, one, require, rows
from db import Chunk, Material, Option, Question, Quiz, Revision, Snapshot
from demo import Demo
from provider import (
    Choice,
    Difficulty,
    Draft,
    Gemini,
    Provider,
    Strict,
    normalize,
    valid,
)

router = APIRouter(prefix="/api")
provider: Provider = Demo() if MODE == "demo" else Gemini()


class QuizInput(Strict):
    title: str = Field(min_length=2, max_length=120)
    minutes: int = Field(ge=1, le=120)


class Generate(Strict):
    materials: list[str] = Field(min_length=1, max_length=12)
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


def review(s, q):
    r = active(s, q)
    chunk = get(s, Chunk, r.chunk)
    return Review(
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


def drafts(s, quiz):
    return [review(s, q) for q in rows(s, Question, quiz=quiz.id, rejected=False)]


def owned(s, u, id):
    instructor(u)
    quiz = get(s, Quiz, id, True)
    course(s, u, quiz.course)
    return quiz


def save(s, quiz, item, q=None):
    if q is None:
        q = Question(quiz=quiz.id, version=0)
        s.add(q)
    q.version += 1
    s.flush()
    r = Revision(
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
    s.add_all([Option(revision=r.id, letter=o.id, text=o.text) for o in item.options])
    return q.id


@router.post("/courses/{id}/quizzes")
def create_quiz(id: str, body: QuizInput, u: Actor, s: DB):
    instructor(u)
    course(s, u, id)
    quiz = Quiz(course=id, **body.model_dump())
    s.add(quiz)
    s.commit()
    return {"id": quiz.id}


@router.get("/quizzes/{id}/studio")
def studio(id: str, u: Actor, s: DB) -> Studio:
    quiz = owned(s, u, id)
    return Studio(
        id=id,
        title=quiz.title,
        minutes=quiz.minutes,
        version=quiz.version,
        questions=drafts(s, quiz),
    )


@router.post("/quizzes/{id}/generate")
def generate(id: str, body: Generate, u: Actor, s: DB):
    quiz = owned(s, u, id)
    previous = drafts(s, quiz)
    old = None
    if body.replace:
        old = one(s, Question, id=body.replace, quiz=id, rejected=False)
        require(old and body.count == 1, "Select a current draft to replace.", 409)
    sources = {}
    for mid in sorted(set(body.materials)):
        budget = 48000 // len(set(body.materials))
        require(one(s, Material, id=mid, course=quiz.course))
        for chunk in s.scalars(
            select(Chunk).filter_by(material=mid).order_by(Chunk.position).limit(60)
        ):
            if re.search(
                r"AIza[\w-]{30,}|BEGIN .*PRIVATE KEY|(?:api[_ -]?key|password)\s*[:=]",
                chunk.text,
                re.IGNORECASE,
            ):
                continue
            budget -= len(chunk.text)
            if budget < 0:
                break
            sources[chunk.id] = chunk.text
    require(
        sources, "No eligible text. Check for sensitive fields or empty pages.", 422
    )
    batch = provider.generate(
        sources,
        body.count,
        body.difficulty,
        [
            r.stem
            for r in previous
            if r.chunkId in sources
            and not re.search(
                r"(?i)api[_ -]?key|password|secret|AIza|private key", r.stem
            )
        ][:100],
    )
    seen = {normalize(r.stem) for r in previous}
    added = []
    for item in batch.questions[: body.count]:
        if (
            item.difficulty != body.difficulty
            or normalize(item.stem) in seen
            or not valid(item, sources)
        ):
            continue
        seen.add(normalize(item.stem))
        added.append(save(s, quiz, item, old))
    require(
        added,
        "No new supported questions. Choose more text or fewer questions."
        + (" Demo mode uses the Sampling fixture." if MODE == "demo" else ""),
        422,
    )
    s.commit()
    return {"ids": added}


def checked(s, u, id, revision):
    q = get(s, Question, id)
    quiz = owned(s, u, q.quiz)
    s.refresh(q)
    r = active(s, q)
    require(
        not q.rejected and r.id == revision, "Draft changed. Refresh to continue.", 409
    )
    return quiz, q, r


@router.patch("/questions/{id}")
def edit(id: str, body: Edit, u: Actor, s: DB):
    quiz, q, r = checked(s, u, id, body.revision)
    require(
        body.chunkId == r.chunk and valid(body, {r.chunk: get(s, Chunk, r.chunk).text}),
        "Use four distinct choices, one exact answer in the quote, and source terms in the prompt and explanation.",
        422,
    )
    require(
        all(
            x.id == id or normalize(x.stem) != normalize(body.stem)
            for x in drafts(s, quiz)
        ),
        "Duplicate question.",
        422,
    )
    save(s, quiz, body, q)
    s.commit()
    return {"id": id}


@router.post("/questions/{id}/approve")
def approve(id: str, body: Version, u: Actor, s: DB):
    _, q, r = checked(s, u, id, body.revision)
    require(
        valid(review(s, q), {r.chunk: get(s, Chunk, r.chunk).text}),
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
        require(
            r.approved and valid(review(s, q), {r.chunk: get(s, Chunk, r.chunk).text}),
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
