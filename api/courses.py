from pathlib import Path

from fastapi import APIRouter, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, func, select
from sqlalchemy.dialects.postgresql import insert

from auth import DB, Actor, course, get, instructor, one, require, rows, student
from db import Attempt, Chunk, Completion, Course, Enrol, Material, Quiz, Snapshot, uid
from ingest import LIMIT, STORE, parse

router = APIRouter(prefix="/api")
EXAMPLES = Path(__file__).resolve().parent.parent / "fixtures"


class Info(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=2, max_length=120)
    description: str = Field(max_length=800, default="")


class Progress(BaseModel):
    done: int
    total: int


class Lesson(BaseModel):
    id: str
    name: str
    completed: bool


class TestInfo(BaseModel):
    id: str
    title: str
    minutes: int
    count: int
    attempt: str | None
    score: int | None


class Summary(Info):
    id: str
    published: bool
    enrolled: bool
    lessons: int
    quizzes: int
    progress: Progress


class Detail(Summary):
    materials: list[Lesson]
    tests: list[TestInfo]


def detail(s, u, c):
    author = u.role == "instructor"
    enrolled = bool(one(s, Enrol, student=u.id, course=c.id))
    materials = [
        Lesson(
            id=m.id,
            name=m.name,
            completed=bool(one(s, Completion, material=m.id, student=u.id)),
        )
        for m in rows(s, Material, course=c.id)
    ]
    tests = []
    for q in rows(s, Quiz, course=c.id, deleted_at=None):
        if not q.version and not author:
            continue
        a = one(s, Attempt, student=u.id, quiz=q.id)
        n = (
            len(a.questions)
            if a
            else len(one(s, Snapshot, quiz=q.id, version=q.version).items)
            if q.version
            else 0
        )
        tests.append(
            TestInfo(
                id=q.id,
                title=q.title,
                count=n,
                minutes=q.minutes,
                attempt=a.id if a else None,
                score=a.score if a else None,
            )
        )
    progress = Progress(
        done=sum(m.completed for m in materials)
        + sum(q.score is not None for q in tests),
        total=len(materials) + len(tests),
    )
    return Detail(
        id=c.id,
        title=c.title,
        description=c.description,
        published=c.published,
        enrolled=enrolled,
        lessons=len(materials),
        quizzes=len(tests),
        materials=materials if author or enrolled else [],
        tests=tests if author or enrolled else [],
        progress=progress,
    )


def summaries(s, u, enrolled_only=False):
    author = u.role == "instructor"
    scope = select(Course.id).where(
        Course.deleted_at.is_(None),
        Course.owner == u.id if author else Course.published,
    )
    if enrolled_only:
        scope = scope.join(Enrol, Enrol.course == Course.id).where(
            Enrol.student == u.id
        )
    scope = scope.cte()
    lessons = (
        select(
            Material.course,
            func.count().label("total"),
            func.count(Completion.id).label("done"),
        )
        .join(scope, scope.c.id == Material.course)
        .outerjoin(
            Completion,
            and_(Completion.material == Material.id, Completion.student == u.id),
        )
        .group_by(Material.course)
        .subquery()
    )
    tests = (
        select(
            Quiz.course,
            func.count().label("total"),
            func.count(Attempt.score).label("done"),
        )
        .join(scope, scope.c.id == Quiz.course)
        .outerjoin(Attempt, and_(Attempt.quiz == Quiz.id, Attempt.student == u.id))
        .where(Quiz.deleted_at.is_(None), True if author else Quiz.version > 0)
        .group_by(Quiz.course)
        .subquery()
    )
    stmt = (
        select(
            Course,
            Enrol.id,
            lessons.c.total,
            lessons.c.done,
            tests.c.total,
            tests.c.done,
        )
        .join(scope, scope.c.id == Course.id)
        .outerjoin(Enrol, and_(Enrol.course == Course.id, Enrol.student == u.id))
        .outerjoin(lessons, lessons.c.course == Course.id)
        .outerjoin(tests, tests.c.course == Course.id)
        .order_by(Course.created.desc())
    )
    return [
        Summary(
            id=c.id,
            title=c.title,
            description=c.description,
            published=c.published,
            enrolled=bool(enrol),
            lessons=m or 0,
            quizzes=q or 0,
            progress=Progress(
                total=(m or 0) + (q or 0), done=(read or 0) + (graded or 0)
            ),
        )
        for c, enrol, m, read, q, graded in s.execute(stmt)
    ]


@router.get("/courses")
def catalogue(s: DB, u: Actor) -> list[Summary]:
    return summaries(s, u)


@router.get("/me/courses")
def mine(s: DB, u: Actor) -> list[Summary]:
    student(u)
    return summaries(s, u, True)


@router.get("/courses/{id}")
def view(id: str, s: DB, u: Actor) -> Detail:
    return detail(s, u, course(s, u, id, False))


@router.get("/courses/{id}/progress")
def progress(id: str, s: DB, u: Actor) -> Progress:
    student(u)
    return detail(s, u, course(s, u, id)).progress


@router.post("/courses")
def create(body: Info, s: DB, u: Actor):
    instructor(u)
    c = Course(owner=u.id, **body.model_dump())
    s.add(c)
    s.commit()
    return {"id": c.id}


@router.patch("/courses/{id}")
def edit(id: str, body: Info, s: DB, u: Actor):
    instructor(u)
    c = course(s, u, id, lock=True)
    c.title, c.description = body.title, body.description
    s.commit()
    return {"id": id}


@router.post("/courses/{id}/publish")
def publish(id: str, s: DB, u: Actor):
    instructor(u)
    c = course(s, u, id, lock=True)
    require(one(s, Material, course=id), "Upload a lesson first.", 409)
    c.published = True
    s.commit()
    return {"id": id}


@router.post("/courses/{id}/enrol")
def enrol(id: str, s: DB, u: Actor):
    student(u)
    course(s, u, id, False)
    s.execute(insert(Enrol).values(student=u.id, course=id).on_conflict_do_nothing())
    s.commit()
    return {"id": id}


@router.post("/courses/{id}/materials")
def upload(id: str, file: UploadFile, s: DB, u: Actor):
    instructor(u)
    course(s, u, id)
    data = file.file.read(LIMIT + 1)
    name = Path(file.filename or "").name
    require(0 < len(name) <= 200, "Choose a shorter file name.", 422)
    parts = parse(data, name)
    STORE.mkdir(parents=True, exist_ok=True)
    m = Material(course=id, name=name, storage=uid())
    s.add(m)
    s.flush()
    s.add_all(
        [
            Chunk(material=m.id, location=loc, text=t, position=i)
            for i, (loc, t) in enumerate(parts)
        ]
    )
    path = STORE / m.storage
    try:
        path.write_bytes(data)
        s.commit()
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return {"id": m.id}


@router.get("/materials/{id}/content")
def download(id: str, s: DB, u: Actor):
    m = get(s, Material, id)
    course(s, u, m.course)
    path = STORE / m.storage
    if not path.is_file():
        # A redeploy can clear the web service's temporary disk. Only offer
        # bundled examples when the complete saved lesson text matches.
        example = EXAMPLES / m.name
        unavailable = (
            "The original upload is unavailable. The lesson text is still saved."
        )
        require(
            example.parent == EXAMPLES and example.is_file(),
            unavailable,
            410,
        )
        saved = s.execute(
            select(Chunk.location, Chunk.text)
            .where(Chunk.material == id)
            .order_by(Chunk.position)
        )
        require(
            [list(row) for row in saved] == parse(example.read_bytes(), m.name),
            unavailable,
            410,
        )
        path = example
    return FileResponse(path, filename=m.name, media_type="application/octet-stream")


@router.get("/materials/{id}/passages")
def read(id: str, s: DB, u: Actor):
    course(s, u, get(s, Material, id).course)
    return [
        {"location": x.location, "text": x.text}
        for x in s.scalars(
            select(Chunk).filter_by(material=id).order_by(Chunk.position)
        )
    ]


@router.put("/materials/{id}/completion")
def complete(id: str, s: DB, u: Actor):
    student(u)
    course(s, u, get(s, Material, id).course)
    s.execute(
        insert(Completion).values(student=u.id, material=id).on_conflict_do_nothing()
    )
    s.commit()
    return {"completed": True}
