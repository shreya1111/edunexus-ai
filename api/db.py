import os
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, sessionmaker

PROD = os.getenv("APP_ENV", "development") == "production"


def database_url():
    """Use the host development database only outside deployed runtimes."""
    value = os.getenv("DATABASE_URL", "").strip()
    deployed = (
        PROD or os.getenv("EDUNEXUS_CONTAINER") == "1" or os.getenv("RENDER") == "true"
    )
    if not value:
        if deployed:
            raise RuntimeError(
                "DATABASE_URL is required. Set the API service's PostgreSQL connection URL. "
                "For Render Postgres use the Internal Database URL in the same region."
            )
        return "postgresql+psycopg://nexus:devonly@127.0.0.1:55482/nexus"
    # Keep encoded credentials and provider-supplied query parameters intact.
    scheme, sep, target = value.partition("://")
    if (
        not sep
        or not target
        or scheme not in {"postgres", "postgresql", "postgresql+psycopg"}
    ):
        raise RuntimeError("DATABASE_URL must be a PostgreSQL connection URL.")
    if PROD and ":devonly@" in value:
        raise RuntimeError("Set a private production database password")
    return "postgresql+psycopg://" + target


URL = database_url()
engine = create_engine(URL, pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)


def now():
    return datetime.now(UTC)


def uid():
    return uuid4().hex


def key():
    return Column(String, primary_key=True, default=uid)


def ref(table):
    return Column(String, ForeignKey(table + ".id"), nullable=False, index=True)


def required(t=String):
    return Column(t, nullable=False)


class Base(DeclarativeBase):
    pass


class DemoUsage(Base):
    __tablename__ = "demo_gemini_usage"
    day = Column(Date, primary_key=True)
    requests = required(Integer)


class User(Base):
    __tablename__ = "users"
    id = key()
    email = Column(String, unique=True, nullable=False)
    password = required()
    role = required()


class Login(Base):
    __tablename__ = "sessions"
    id = key()
    user = ref("users")
    expiry = required(DateTime(timezone=True))
    csrf = required()


class Course(Base):
    __tablename__ = "courses"
    deleted_at = Column(DateTime(timezone=True))
    id = key()
    owner = ref("users")
    title = required()
    description = required()
    published = Column(Boolean, nullable=False, default=False)
    created = Column(DateTime(timezone=True), nullable=False, default=now)


class Material(Base):
    __tablename__ = "materials"
    id = key()
    course = ref("courses")
    name = required()
    storage = required()
    created = Column(DateTime(timezone=True), nullable=False, default=now)


class Chunk(Base):
    __tablename__ = "chunks"
    id = key()
    material = ref("materials")
    position = required(Integer)
    location = required()
    text = required()


class Enrol(Base):
    __tablename__ = "enrolments"
    id = key()
    student = ref("users")
    course = ref("courses")
    __table_args__ = (UniqueConstraint("student", "course"),)


class Completion(Base):
    __tablename__ = "completions"
    id = key()
    student = ref("users")
    material = ref("materials")
    __table_args__ = (UniqueConstraint("student", "material"),)


class Quiz(Base):
    __tablename__ = "quizzes"
    deleted_at = Column(DateTime(timezone=True))
    id = key()
    course = ref("courses")
    title = required()
    minutes = required(Integer)
    version = Column(Integer, nullable=False, default=0)
    created = Column(DateTime(timezone=True), nullable=False, default=now)


class Question(Base):
    __tablename__ = "questions"
    id = key()
    quiz = ref("quizzes")
    version = required(Integer)
    rejected = Column(Boolean, default=False, nullable=False)
    created = Column(DateTime(timezone=True), nullable=False, default=now)


class Revision(Base):
    __tablename__ = "revisions"
    id = key()
    question = ref("questions")
    version = required(Integer)
    chunk = ref("chunks")
    quote = required()
    stem = required()
    explanation = required()
    difficulty = required()
    correct = required()
    verification = Column(String)
    evidence = Column(String)
    feedback = Column(String)
    approved = Column(Boolean, nullable=False, default=False)
    __table_args__ = (UniqueConstraint("question", "version"),)


class Option(Base):
    __tablename__ = "options"
    id = key()
    revision = ref("revisions")
    letter = required()
    text = required()
    __table_args__ = (UniqueConstraint("revision", "letter"),)


class Snapshot(Base):
    __tablename__ = "snapshots"
    id = key()
    quiz = ref("quizzes")
    version = required(Integer)
    items = required(JSON)
    __table_args__ = (UniqueConstraint("quiz", "version"),)


class Attempt(Base):
    __tablename__ = "attempts"
    id = key()
    student = ref("users")
    quiz = ref("quizzes")
    snapshot = ref("snapshots")
    questions = required(JSON)
    start = required(DateTime(timezone=True))
    deadline = required(DateTime(timezone=True))
    score = Column(Integer)
    submitted = Column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("student", "quiz"),)


class Answer(Base):
    __tablename__ = "answers"
    id = key()
    attempt = ref("attempts")
    question = ref("questions")
    option = ref("options")
    __table_args__ = (UniqueConstraint("attempt", "question"),)
