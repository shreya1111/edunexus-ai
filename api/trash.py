"""Instructor trash. A course hides its children without changing their own state."""

from fastapi import APIRouter
from sqlalchemy import select

from auth import DB, Actor, course, get, instructor, require
from db import Attempt, Course, Quiz, now

router = APIRouter(prefix="/api")


@router.get("/trash")
def trash(u: Actor, s: DB):
    instructor(u)
    courses = select(Course).where(Course.owner == u.id, Course.deleted_at.is_not(None))
    quizzes = (
        select(Quiz, Course.title)
        .join(Course, Course.id == Quiz.course)
        .where(
            Course.owner == u.id,
            Course.deleted_at.is_(None),
            Quiz.deleted_at.is_not(None),
        )
    )
    return [
        {"kind": "course", "id": c.id, "title": c.title, "published": c.published}
        for c in s.scalars(courses.order_by(Course.deleted_at.desc()))
    ] + [
        {
            "kind": "quiz",
            "id": q.id,
            "title": q.title,
            "course": title,
            "published": bool(q.version),
        }
        for q, title in s.execute(quizzes.order_by(Quiz.deleted_at.desc()))
    ]


def move_to_trash(s, item, scope):
    timestamp = now()
    active = s.scalar(
        select(Attempt.id)
        .join(Quiz, Quiz.id == Attempt.quiz)
        .where(scope, Attempt.submitted.is_(None), Attempt.deadline > timestamp)
        .limit(1)
    )
    require(
        not active,
        "A student is taking a quiz. Try again after the attempt ends.",
        409,
    )
    item.deleted_at = timestamp
    s.commit()
    return {"id": item.id}


@router.delete("/courses/{id}")
def delete_course(id: str, u: Actor, s: DB):
    instructor(u)
    item = course(s, u, id, lock=True)
    return move_to_trash(s, item, Quiz.course == id)


@router.delete("/quizzes/{id}")
def delete_quiz(id: str, u: Actor, s: DB):
    instructor(u)
    item = get(s, Quiz, id, True)
    course(s, u, item.course, lock=True)
    return move_to_trash(s, item, Quiz.id == id)


@router.post("/courses/{id}/restore")
def restore_course(id: str, u: Actor, s: DB):
    instructor(u)
    item = s.get(Course, id, with_for_update=True)
    require(item and item.owner == u.id and item.deleted_at is not None)
    item.deleted_at = None
    s.commit()
    return {"id": id}


@router.post("/quizzes/{id}/restore")
def restore_quiz(id: str, u: Actor, s: DB):
    instructor(u)
    item = s.get(Quiz, id, with_for_update=True)
    require(item and item.deleted_at is not None)
    course(s, u, item.course, lock=True)
    item.deleted_at = None
    s.commit()
    return {"id": id}
