import asyncio
import contextlib
import logging
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

import assessment
import auth
import courses
import db
import studio
import trash


async def worker():
    while True:
        try:
            await asyncio.to_thread(assessment.sweep)
        except Exception:
            logging.getLogger(__name__).exception("Expiry sweep failed")
        await asyncio.sleep(3)


@contextlib.asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(worker())
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="EduNexus AI", lifespan=lifespan)


@app.middleware("http")
async def guard(req: Request, call_next):
    if req.method not in ("GET", "HEAD", "OPTIONS"):
        if (
            req.headers.get("X-Requested-With") != "EduNexus"
            or req.headers.get("Sec-Fetch-Site") == "cross-site"
        ):
            return JSONResponse({"detail": "Request blocked. Reload the page."}, 403)
        if int(req.headers.get("content-length", "0")) > 11 * 1024 * 1024:
            return JSONResponse({"detail": "Choose a file up to 10 MB."}, 413)
    response = await call_next(req)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    if req.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def bad_input(req, err):
    e = err.errors()[0]
    return JSONResponse({"detail": f"{e['loc'][-1]} — {e['msg']}"}, 422)


@app.get("/api/health")
def health():
    with db.engine.connect() as conn:
        conn.execute(text("select 1 from users limit 1"))
    return {
        "ok": True,
        "demo": auth.MODE == "demo" and not db.PROD,
        "demoLogins": auth.demo_logins(),
    }


for m in [auth, courses, studio, assessment, trash]:
    app.include_router(m.router)
static = Path(os.getenv("STATIC_DIR", "../web/dist"))
if static.exists():
    app.mount("/", StaticFiles(directory=static, html=True))
