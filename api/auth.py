import hashlib
import os
import secrets
import time
from collections import deque
from datetime import timedelta
from threading import Lock
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as Db

import db
from db import Login, User

router = APIRouter(prefix="/api")
hasher = PasswordHasher()
MODE = os.getenv("PROVIDER", "gemini" if db.PROD else "demo")
if MODE not in ("gemini", "demo") or (db.PROD and MODE == "demo"):
    raise RuntimeError("Set PROVIDER=gemini in production")

DEMO_EMAILS = {"instructor@demo.test", "student@demo.test"}


def demo_logins():
    return not db.PROD and (MODE == "demo" or os.getenv("DEMO_LOGINS") == "1")


def allow_account(u):
    # Shared credentials must not carry over into a production deployment.
    if u.email in DEMO_EMAILS and (
        db.PROD or (os.getenv("RENDER") == "true" and not demo_logins())
    ):
        raise HTTPException(403, "Demo accounts are disabled on this server.")
    return u


def require(ok, message="Not found", status=404):
    if not ok:
        raise HTTPException(status, message)


def database():
    with db.Session() as s:
        yield s


DB = Annotated[Db, Depends(database)]


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current(request: Request, s: DB):
    login = s.get(Login, digest(request.cookies.get("session", "")))
    require(login and login.expiry > db.now(), "Please sign in again.", 401)
    if request.method not in ("GET", "HEAD"):
        require(
            request.headers.get("X-CSRF") == login.csrf,
            "Reload the page and retry.",
            403,
        )
    request.state.login = login
    return allow_account(s.get(User, login.user))


Actor = Annotated[User, Depends(current)]


class Credentials(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    password: str = Field(min_length=8, max_length=128)


class Profile(BaseModel):
    email: str
    role: str
    csrf: str
    provider: str


def identity(u, login):
    return Profile(email=u.email, role=u.role, csrf=login.csrf, provider=MODE)


def issue(s, u, response):
    allow_account(u)
    token = secrets.token_urlsafe(32)
    login = Login(
        id=digest(token),
        user=u.id,
        csrf=secrets.token_urlsafe(32),
        expiry=db.now() + timedelta(hours=12),
    )
    s.add(login)
    s.commit()
    response.set_cookie(
        "session",
        token,
        max_age=43200,
        httponly=True,
        secure=db.PROD or os.getenv("RENDER") == "true",
        samesite="lax",
        path="/api",
    )
    return identity(u, login)


_windows = {}
_guard = Lock()


def limit(key, maximum):
    with _guard:
        now = time.monotonic()
        for name, entries in list(_windows.items()):
            if entries[-1] <= now - 60:
                del _windows[name]
        window = _windows.setdefault(key, deque())
        while window and window[0] <= now - 60:
            window.popleft()
        if len(window) >= maximum:
            delay = int(61 + window[0] - now)
            raise HTTPException(
                429,
                f"Too many requests. Retry in {delay} seconds.",
                headers={"Retry-After": str(delay)},
            )
        window.append(now)


@router.post("/auth/signup")
def signup(body: Credentials, s: DB, response: Response, request: Request) -> Profile:
    limit(("signup", request.client.host if request.client else "unknown"), 30)
    require(body.email.lower() not in DEMO_EMAILS, "Email already registered.", 409)
    u = User(
        email=body.email.lower(), password=hasher.hash(body.password), role="student"
    )
    s.add(u)
    try:
        s.flush()
    except IntegrityError:
        raise HTTPException(409, "Email already registered.")
    return issue(s, u, response)


@router.post("/auth/login")
def signin(body: Credentials, s: DB, response: Response, request: Request) -> Profile:
    limit(("login", request.client.host if request.client else "unknown"), 60)
    limit(("account", body.email.lower()), 20)
    u = s.scalar(select(User).filter_by(email=body.email.lower()))
    try:
        if not u or not hasher.verify(u.password, body.password):
            raise VerifyMismatchError()
    except VerifyMismatchError:
        raise HTTPException(401, "Check your email and password.")
    return issue(s, u, response)


@router.post("/auth/logout")
def logout(request: Request, response: Response, s: DB, u: Actor):
    s.delete(request.state.login)
    s.commit()
    response.delete_cookie("session", path="/api")
    return {"ok": True}


@router.get("/me")
def me(request: Request, u: Actor) -> Profile:
    return identity(u, request.state.login)


def instructor(u):
    require(u.role == "instructor", "Instructor access required.", 403)


def student(u):
    require(u.role == "student", "Student access required.", 403)


def get(s, model, id, lock=False):
    val = s.get(model, id, with_for_update=lock)
    require(val)
    if model in (db.Course, db.Quiz):
        require(val.deleted_at is None)
    return val


def one(s, model, **filters):
    return s.scalar(select(model).filter_by(**filters))


def rows(s, model, **filters):
    return s.scalars(select(model).filter_by(**filters).order_by(model.created)).all()


def course(s, u, id, enrolled=True, lock=False):
    c = get(s, db.Course, id, lock)
    if u.role == "instructor":
        require(c.owner == u.id)
    else:
        require(
            c.published and (not enrolled or one(s, db.Enrol, course=id, student=u.id))
        )
    return c
