import random
from datetime import datetime, timedelta

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

import db
from auth import DB, Actor, course, get, one, require, student
from db import Answer, Attempt, Quiz, Session, Snapshot

router = APIRouter(prefix="/api")


class PublicOption(BaseModel):
    id: str
    text: str


class PublicQuestion(BaseModel):
    id: str
    stem: str
    options: list[PublicOption]


class State(BaseModel):
    id: str
    serverTime: datetime
    expiry: datetime
    questions: list[PublicQuestion]
    answers: dict[str, str]
    submitted: bool


class Result(BaseModel):
    score: int
    total: int
    submitted: datetime


class Selection(BaseModel):
    optionId: str


def shuffled(snapshot, rng=None):
    rng = rng or random.SystemRandom()
    questions = [
        PublicQuestion.model_validate(item).model_dump() for item in snapshot.items
    ]
    rng.shuffle(questions)
    for q in questions:
        rng.shuffle(q["options"])
    return questions


def answers(s, a):
    return {
        x.question: x.option for x in s.scalars(select(Answer).filter_by(attempt=a.id))
    }


def finish(s, a, force=False):
    if a.submitted or (not force and a.deadline > db.now()):
        return
    selected = answers(s, a)
    a.score = sum(
        selected.get(x["id"]) == x["key"] for x in get(s, Snapshot, a.snapshot).items
    )
    a.submitted = min(db.now(), a.deadline)
    s.commit()


def sweep():
    with Session() as s:
        for id in s.scalars(
            select(Attempt.id).where(
                Attempt.submitted.is_(None), Attempt.deadline <= db.now()
            )
        ).all():
            finish(s, get(s, Attempt, id, True))


def access(s, u, id):
    student(u)
    a = get(s, Attempt, id, True)
    require(a.student == u.id)
    course(s, u, get(s, Quiz, a.quiz).course)
    finish(s, a)
    return a


def state(s, a):
    return State(
        id=a.id,
        serverTime=db.now(),
        expiry=a.deadline,
        questions=a.questions,
        answers=answers(s, a),
        submitted=bool(a.submitted),
    )


@router.post("/quizzes/{id}/attempts")
def start(id: str, u: Actor, s: DB) -> State:
    student(u)
    quiz = get(s, Quiz, id, True)
    # Serialize new attempts with deletion of either the quiz or its course.
    course(s, u, quiz.course, lock=True)
    require(quiz.version)
    a = one(s, Attempt, quiz=id, student=u.id)
    if a:
        return state(s, access(s, u, a.id))
    snapshot = one(s, Snapshot, quiz=id, version=quiz.version)
    t = db.now()
    a = Attempt(
        student=u.id,
        quiz=id,
        snapshot=snapshot.id,
        start=t,
        deadline=t + timedelta(minutes=quiz.minutes),
        questions=shuffled(snapshot),
    )
    s.add(a)
    s.commit()
    return state(s, a)


@router.get("/attempts/{id}")
def resume(id: str, u: Actor, s: DB) -> State:
    return state(s, access(s, u, id))


@router.put("/attempts/{id}/answers/{questionId}")
def answer(id: str, questionId: str, body: Selection, u: Actor, s: DB):
    a = access(s, u, id)
    require(
        not a.submitted and db.now() < a.deadline,
        "Time is up or the quiz was submitted.",
        409,
    )
    require(
        any(
            q["id"] == questionId
            and any(o["id"] == body.optionId for o in q["options"])
            for q in a.questions
        ),
        "Invalid question or option.",
        422,
    )
    row = one(s, Answer, attempt=id, question=questionId)
    if not row:
        row = Answer(attempt=id, question=questionId)
    row.option = body.optionId
    s.add(row)
    s.commit()
    return {"saved": True}


def grade(a):
    return Result(score=a.score, total=len(a.questions), submitted=a.submitted)


@router.post("/attempts/{id}/submit")
def submit(id: str, u: Actor, s: DB) -> Result:
    a = access(s, u, id)
    finish(s, a, True)
    return grade(a)


@router.get("/attempts/{id}/result")
def result(id: str, u: Actor, s: DB) -> Result:
    a = access(s, u, id)
    require(a.submitted, "Quiz still in progress.", 409)
    return grade(a)
