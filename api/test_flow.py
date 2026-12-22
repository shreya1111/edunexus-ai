import os
import random
from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL", "postgresql+psycopg://nexus:devonly@127.0.0.1:55482/nexus_test"
)
assert make_url(os.environ["DATABASE_URL"]).database.endswith("_test")
os.environ["PROVIDER"] = "demo"
import assessment
import auth
import courses
import db
import provider
import studio
from fixtures import root
from main import app


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(courses, "STORE", tmp_path)
    monkeypatch.setattr(auth, "_windows", {})
    emails = {}
    with db.Session.begin() as s:
        for role in ("student", "instructor", "other"):
            emails[role] = role + db.uid() + "@demo.test"
            s.add(
                db.User(
                    email=emails[role],
                    role="student" if role == "student" else "instructor",
                    password=auth.hasher.hash("samplePass!"),
                )
            )
            s.flush()
    return [client(emails[role]) for role in ("instructor", "student", "other")]


def client(email=None):
    c = TestClient(app)
    c.headers["X-Requested-With"] = "EduNexus"
    path = "login" if email else "signup"
    r = c.post(
        "/api/auth/" + path,
        json={"email": email or db.uid() + "@example.test", "password": "samplePass!"},
    )
    assert r.status_code == 200, r.text
    c.headers["X-CSRF"] = r.json()["csrf"]
    return c


def post(c, path, data=None, code=200, **kw):
    r = c.post("/api/" + path, json=data, **kw)
    assert r.status_code == code, r.text
    return r.json()


def upload(c, id, name="Sampling.docx"):
    return post(
        c, f"courses/{id}/materials", files={"file": (name, (root / name).read_bytes())}
    )["id"]


def create(i):
    return post(i, "courses", {"title": "Signals and systems"})["id"]


def prepare(i):
    id = create(i)
    m = upload(i, id, "Untrusted.docx")
    q = post(i, f"courses/{id}/quizzes", {"title": "Sampling quiz", "minutes": 1})["id"]
    params = {"count": 3, "materials": [m], "difficulty": "Medium"}
    post(i, f"quizzes/{q}/generate", params)
    questions = i.get(f"/api/quizzes/{q}/studio").json()["questions"]
    assert len(questions) == 3 and "pineapple" not in str(questions)
    return id, m, q, questions


def test_uploads(setup):
    i, s, o = setup
    id = create(i)
    for ext in ["pdf", "doc", "docx"]:
        m = upload(i, id, "Sampling." + ext)
        path = f"/api/materials/{m}/content"
        assert i.get(path).content == (root / ("Sampling." + ext)).read_bytes()
        assert o.get(path).status_code == s.get(path).status_code == 404
        assert "Nyquist" in i.get(f"/api/materials/{m}/passages").text
    for name in ("bad.pdf", "bad.doc", "bad.docx", "bad.exe"):
        post(i, f"courses/{id}/materials", files={"file": (name, b"garbage")}, code=422)
    post(
        i,
        f"courses/{id}/materials",
        files={"file": ("big.pdf", b"0" * (10485761))},
        code=413,
    )


def test_restored_sample_download_requires_matching_lesson(setup, tmp_path):
    i, student, other = setup
    cid = create(i)
    for name in ("Routing.pdf", "NormalForms.doc"):
        mid = upload(i, cid, name)
        path = f"/api/materials/{mid}/content"
        with db.Session() as session:
            (tmp_path / session.get(db.Material, mid).storage).unlink()
        assert i.get(path).content == (root / name).read_bytes()
        assert student.get(path).status_code == other.get(path).status_code == 404
        with db.Session.begin() as session:
            auth.one(session, db.Chunk, material=mid).text = "Different content"
        assert i.get(path).status_code == 410


def test_trash_ownership_and_nested_restore(setup):
    i, student, other = setup
    cid, mid, qid, questions = prepare(i)
    course, quiz = f"courses/{cid}", f"quizzes/{qid}"
    assert student.get("/api/trash").status_code == 403
    for path in (quiz, course):
        url = "/api/" + path
        assert student.delete(url).status_code == 403
        assert other.delete(url).status_code == 404
        assert i.delete(url, headers={"X-CSRF": "invalid"}).status_code == 403
        assert i.delete(url).status_code == 200
        assert i.delete(url).status_code == 404
        assert other.get("/api/trash").json() == []
        post(other, path + "/restore", code=404)
        post(student, path + "/restore", code=403)
        assert i.get("/api/trash").json()[0]["id"] == path.split("/")[1]
    assert i.get("/api/courses").json() == []
    assert i.get(f"/api/materials/{mid}/content").status_code == 404
    post(i, quiz + "/restore", code=404)
    post(i, course + "/restore")
    assert i.get("/api/" + course).json()["tests"] == []
    assert i.get("/api/" + quiz + "/studio").status_code == 404
    assert i.get("/api/courses").json()[0]["quizzes"] == 0
    post(i, quiz + "/restore")
    assert i.get("/api/trash").json() == []
    assert i.get("/api/" + quiz + "/studio").json()["questions"] == questions
    assert (
        i.get(f"/api/materials/{mid}/content").content
        == (root / "Untrusted.docx").read_bytes()
    )


def test_trash_protects_active_attempts_and_restores_progress(setup):
    i, student, _ = setup
    cid, mid, qid, questions = prepare(i)
    course, quiz = f"courses/{cid}", f"quizzes/{qid}"
    for q in questions:
        post(i, "questions/" + q["id"] + "/approve", {"revision": q["revision"]})
    post(i, quiz + "/publish", {"revisions": [q["revision"] for q in questions]})
    post(i, course + "/publish")
    post(student, course + "/enrol")
    assert student.put(f"/api/materials/{mid}/completion").status_code == 200
    attempt = post(student, quiz + "/attempts")
    for path in [quiz, course]:
        assert i.delete("/api/" + path).status_code == 409
    attempt_path = "attempts/" + attempt["id"]
    result = post(student, attempt_path + "/submit")
    for path in [quiz, course]:
        assert i.delete("/api/" + path).status_code == 200
        post(student, quiz + "/attempts", code=404)
        assert student.get("/api/" + attempt_path).status_code == 404
        assert i.get("/api/" + quiz + "/studio").status_code == 404
        if path == course:
            assert student.get("/api/me/courses").json() == []
            assert not any(x["id"] == cid for x in student.get("/api/courses").json())
            assert student.get(f"/api/materials/{mid}/passages").status_code == 404
        else:
            assert student.get("/api/me/courses").json()[0]["progress"] == {
                "total": 1,
                "done": 1,
            }
            assert student.get("/api/" + course).json()["tests"] == []
        post(i, path + "/restore")
        detail = student.get("/api/" + course).json()
        assert detail["progress"] == {"total": 2, "done": 2}
        assert detail["tests"][0]["score"] == result["score"]
        assert post(student, quiz + "/attempts")["id"] == attempt["id"]


def test_flow(setup, monkeypatch):
    i, s, o = setup
    id, m, q, items = prepare(i)
    assert s.get(f"/api/courses/{id}").status_code == 404
    assert o.get(f"/api/quizzes/{q}/studio").status_code == 404
    post(
        i,
        f"quizzes/{q}/generate",
        {"count": 1, "materials": [upload(i, create(i))], "difficulty": "Easy"},
        404,
    )
    pub = f"quizzes/{q}/publish"
    selected = {"revisions": [item["revision"] for item in items]}
    post(i, pub, selected, 409)
    for r in items:
        post(i, "questions/" + r["id"] + "/approve", {"revision": r["revision"]})
    post(i, pub, selected)
    post(i, f"courses/{id}/publish")
    assert s.get(f"/api/materials/{m}/content").status_code == 404
    for _ in range(2):
        post(s, f"courses/{id}/enrol")
    assert s.get(f"/api/materials/{m}/content").status_code == 200
    assert s.put(f"/api/materials/{m}/completion").status_code == 200
    start = f"quizzes/{q}/attempts"
    a = post(s, start)
    for k in (
        "key",
        "quote",
        "explanation",
        "correctOptionId",
        "approved",
        "revision",
        "chunkId",
    ):
        assert k not in str(a)
    assert post(s, start)["questions"] == a["questions"]
    path = "attempts/" + a["id"]
    assert s.get("/api/" + path).json()["questions"] == a["questions"]
    assert i.get("/api/" + path).status_code == 403
    r = items[0]
    edit = {k: v for k, v in r.items() if k in studio.Edit.model_fields}
    edit["stem"] = "In this lesson, " + r["stem"]
    assert i.patch("/api/questions/" + r["id"], json=edit).status_code == 200
    assert not i.get(f"/api/quizzes/{q}/studio").json()["questions"][0]["approved"]
    post(i, pub, selected, 409)
    assert post(s, start)["questions"] == a["questions"]
    question = next(x for x in a["questions"] if x["id"] == r["id"])
    url = "/api/" + path + "/answers/" + r["id"]
    assert s.put(url, json={"optionId": "bad"}).status_code == 422
    choice = next(x["id"] for x in question["options"] if x["text"] == "half")
    assert s.put(url, json={"optionId": choice}).status_code == 200
    assert s.get("/api/" + path).json()["answers"][r["id"]] == choice
    res = post(s, path + "/submit")
    assert res["score"] == 1 and res["total"] == 3 and post(s, path + "/submit") == res
    assert s.get(f"/api/courses/{id}/progress").json() == {"done": 2, "total": 2}
    email = s.get("/api/me").json()["email"]
    post(s, "auth/logout")
    assert s.get("/api/me").status_code == 401
    assert client(email).get("/api/" + path + "/result").json() == res
    other = client()
    assert other.get("/api/" + path).status_code == 404
    post(other, f"courses/{id}/enrol")
    b = post(other, start)
    url = url.replace(a["id"], b["id"])
    assert other.put(url, json={"optionId": choice}).status_code == 200
    future = db.now() + timedelta(minutes=2)
    monkeypatch.setattr(db, "now", lambda: future)
    assessment.sweep()
    assert other.put(url, json={"optionId": choice}).status_code == 409
    assert other.get("/api/attempts/" + b["id"] + "/result").json()["score"] == 1


def test_security():
    c = client()
    assert c.get("/api/me").json()["role"] == "student"
    post(c, "courses", {"title": "Oops"}, 403)
    c.headers["X-CSRF"] = "wrong"
    post(c, "auth/logout", code=403)
    assert TestClient(app).post("/api/auth/login").status_code == 403


def test_evidence(monkeypatch):
    text = {"x": "The Nyquist frequency equals half the sampling rate."}
    q = studio.Demo().generate(text, 1, "Easy", []).questions[0]
    assert provider.valid(q, text)
    assert not provider.valid(q, {})
    assert not provider.valid(q, {"x": "unrelated material"})
    assert not provider.valid(q.model_copy(update={"stem": "What is a rainbow?"}), text)
    assert not provider.valid(q.model_copy(update={"correctOptionId": "C"}), text)
    q.options[2].text = q.options[1].text
    assert not provider.valid(q, text)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(HTTPException) as e:
        provider.Gemini().generate(text, 1, "Easy", [])
    assert e.value.status_code == 503


def test_shuffle():
    snap = SimpleNamespace(
        items=[
            {
                "id": str(i),
                "stem": "Question",
                "options": [{"id": str(j), "text": str(j)} for j in range(4)],
            }
            for i in range(8)
        ]
    )

    def run(seed):
        return assessment.shuffled(snap, random.Random(seed))

    assert run(1) == run(1) != run(2)
    assert len({str(q["options"]) for q in run(1)}) > 1


def test_blank_encrypted_and_empty_progress(setup):
    import pymupdf

    i, _, _ = setup
    course_id = create(i)
    assert i.get("/api/courses/" + course_id).json()["progress"] == {
        "done": 0,
        "total": 0,
    }
    post(i, f"courses/{course_id}/publish", code=409)
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.draw_rect(pymupdf.Rect(5, 5, 60, 60))
        result = post(
            i,
            f"courses/{course_id}/materials",
            files={"file": ("scan.pdf", doc.tobytes())},
            code=422,
        )
        assert "OCR" in result["detail"]
        page.insert_text((30, 30), "Protected")
        data = doc.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="student"
        )
        result = post(
            i,
            f"courses/{course_id}/materials",
            files={"file": ("private.pdf", data)},
            code=422,
        )
        assert "encryption" in result["detail"]


def test_regenerate_reject_and_republish(setup):
    i, s, _ = setup
    course_id, m, q, questions = prepare(i)
    r = questions[0]
    stale = {"revision": r["revision"]}
    target = "questions/" + r["id"]
    post(i, target + "/approve", stale)
    post(i, f"quizzes/{q}/publish", {"revisions": [r["revision"]]})
    post(i, f"courses/{course_id}/publish")
    post(s, f"courses/{course_id}/enrol")
    old = post(s, f"quizzes/{q}/attempts")
    post(
        i,
        f"quizzes/{q}/generate",
        {
            "materials": [m],
            "difficulty": "Hard",
            "count": 1,
            "replace": r["id"],
            "revision": r["revision"],
        },
    )
    fresh = i.get(f"/api/quizzes/{q}/studio").json()["questions"][0]
    assert fresh["stem"] != r["stem"] and not fresh["approved"]
    post(i, target + "/approve", stale, 409)
    post(i, target + "/approve", {"revision": fresh["revision"]})
    post(i, f"quizzes/{q}/publish", {"revisions": [fresh["revision"]]})
    post(i, target + "/reject", {"revision": fresh["revision"]})
    post(i, f"quizzes/{q}/publish", {"revisions": [fresh["revision"]]}, 409)
    assert post(s, f"quizzes/{q}/attempts")["questions"] == old["questions"]
    new = client()
    post(new, f"courses/{course_id}/enrol")
    assert post(new, f"quizzes/{q}/attempts")["questions"][0]["stem"] == fresh["stem"]
    assert post(s, "attempts/" + old["id"] + "/submit")["score"] == 0


def test_expired_session(monkeypatch):
    c = client()
    future = db.now() + timedelta(hours=13)
    monkeypatch.setattr(db, "now", lambda: future)
    assert c.get("/api/me").status_code == 401


@pytest.mark.parametrize("name", ["Routing.pdf", "Scheduling.docx", "NormalForms.doc"])
def test_extraction(name):
    from fixtures import lessons
    from ingest import parse

    parts = parse((root / name).read_bytes(), name)
    assert all(line in " ".join(text for _, text in parts) for line in lessons[name])
    assert all(
        loc.startswith("Page" if name.endswith("pdf") else "Paragraph")
        for loc, _ in parts
    )


def edited(r, stem):
    return {
        **{k: v for k, v in r.items() if k in studio.Edit.model_fields},
        "stem": stem,
    }


def test_review_binding(setup, monkeypatch):
    i, _, _ = setup
    _, _, q, items = prepare(i)
    original = items[0]
    path = "questions/" + original["id"]

    def current():
        return i.get(f"/api/quizzes/{q}/studio").json()["questions"][0]

    def change(stem):
        assert i.patch("/api/" + path, json=edited(current(), stem)).status_code == 200
        return current()

    def blocked(r):
        assert not r["approved"] and r["feedback"]
        post(i, path + "/approve", {"revision": r["revision"]}, 409)
        post(i, f"quizzes/{q}/publish", {"revisions": [r["revision"]]}, 409)

    post(i, path + "/approve", {"revision": original["revision"]})
    wrong = "What fraction of the sampling rate gives twice the Nyquist frequency?"
    blocked(change(wrong))
    good = change(
        "How large is the Nyquist frequency as a fraction of the sampling rate?"
    )
    assert good["verification"] == "demo" and not good["approved"]
    post(i, path + "/approve", {"revision": good["revision"]})
    with db.Session.begin() as session:
        session.get(db.Chunk, good["chunkId"]).text += " New evidence."
    blocked(current())
    monkeypatch.setattr(studio, "MODE", "gemini")

    class Reviewer:
        result = False

        def verify(self, item):
            if self.result is None:
                raise HTTPException(504, "Temporary outage")
            return self.result

    fake = Reviewer()
    monkeypatch.setattr(studio, "provider", fake)
    blocked(change(wrong))
    blocked(change(original["stem"]))
    fake.result = None
    blocked(change(original["stem"]))
    fake.result = True
    ok = change(original["stem"])
    assert ok["verification"] == "gemini"
    post(i, path + "/approve", {"revision": ok["revision"]})
    with db.Session.begin() as session:
        session.get(db.Revision, ok["revision"]).verification = None
    blocked(current())


def test_selection_and_coverage(setup):
    i, _, _ = setup
    course, m, q, items = prepare(i)
    with db.Session.begin() as session:
        ids = [m]
        for n in range(12):
            mid = db.uid()
            ids.append(mid)
            session.add(
                db.Material(id=mid, name=str(n), course=course, storage=db.uid())
            )
            session.flush()
            if not n:
                for pos in range(100):
                    text = "passage " + str(pos) + " x" * 740
                    if pos == 13:
                        text = "password=excluded"
                    if pos == 99:
                        text += " Unique closing fact"
                    session.add(
                        db.Chunk(
                            material=mid, position=pos, location=str(pos), text=text
                        )
                    )
        session.flush()
        sources, coverage = studio.select_context(session, course, ids[:12])
        context = " ".join(sources.values())
        assert all(
            x in context for x in ["passage 0 ", "passage 50 ", "Unique closing fact"]
        )
        assert "excluded" not in context
        assert 44000 < sum(map(len, sources.values())) <= 48000
        assert sum(r["excluded"] for r in coverage) == 1
    path = f"quizzes/{q}/generate"
    for count, code in [(0, 422), (1, 200), (12, 200), (13, 422)]:
        post(
            i, path, {"materials": ids[:count], "count": 1, "difficulty": "Easy"}, code
        )
    post(i, path, {"materials": [m], "count": 1, "difficulty": "Easy"})
    r = items[0]
    post(i, "questions/" + r["id"] + "/approve", {"revision": r["revision"]})
    result = post(
        i,
        path,
        {
            "materials": [m],
            "count": 1,
            "difficulty": "Easy",
            "replace": r["id"],
            "revision": r["revision"],
        },
        422,
    )
    assert "0 unused" in result["detail"]
    assert i.get(f"/api/quizzes/{q}/studio").json()["questions"][0]["approved"]


@pytest.mark.parametrize("race", ["reject", "edit", "replace"])
def test_generation_concurrency(setup, monkeypatch, race):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    i, _, _ = setup
    _, m, q, items = prepare(i)
    second = client(i.get("/api/me").json()["email"])
    r = items[0]
    body = {
        "materials": [m],
        "count": 1,
        "difficulty": "Hard",
        "replace": r["id"],
        "revision": r["revision"],
    }
    path = f"quizzes/{q}/generate"
    started, release = Event(), Event()

    class Slow(studio.Demo):
        calls = 0

        def generate(self, *args):
            self.calls += 1
            if self.calls == 1:
                assert db.engine.pool.checkedout() == 0
                started.set()
                assert release.wait(8)
            return super().generate(*args)

    slow = Slow()
    monkeypatch.setattr(studio, "provider", slow)
    with ThreadPoolExecutor() as pool:
        waiting = pool.submit(post, i, path, body, 409)
        assert started.wait(5)
        assert second.get(f"/api/quizzes/{q}/studio").status_code == 200
        target = "questions/" + r["id"]
        if race == "reject":
            post(second, target + "/reject", {"revision": r["revision"]})
        elif race == "edit":
            assert (
                second.patch(
                    "/api/" + target, json=edited(r, "In this lesson, " + r["stem"])
                ).status_code
                == 200
            )
        else:
            post(second, path, body)
        release.set()
        waiting.result()
    calls = slow.calls
    post(i, path, body, 409)
    assert calls == slow.calls
    after = i.get(f"/api/quizzes/{q}/studio").json()["questions"]
    if race == "edit":
        assert after[0]["stem"].startswith("In this lesson")
    assert len(after) == (2 if race == "reject" else 3)


def test_catalogue_queries(setup):
    from sqlalchemy import event

    i, student, _ = setup
    counts = []

    def count(*args):
        counts.append(1)

    for n in (1, 20):
        for _ in range(n):
            create(i)
        counts.clear()
        event.listen(db.engine, "before_cursor_execute", count)
        try:
            result = i.get("/api/courses").json()
        finally:
            event.remove(db.engine, "before_cursor_execute", count)
        assert len(counts) == 3
        assert len(result) == (1 if n == 1 else 21)
        assert not any("materials" in x or "tests" in x for x in result)
    assert result[0]["id"] not in student.get("/api/courses").text


def test_limits(monkeypatch):
    monkeypatch.setattr(auth, "_windows", {})
    auth.limit("test", 1)
    with pytest.raises(HTTPException) as err:
        auth.limit("test", 1)
    assert err.value.status_code == 429 and int(err.value.headers["Retry-After"]) > 0


def test_configuration_and_production(setup, monkeypatch):
    i, s, _ = setup
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-secret")
    assert "synthetic-secret" not in i.get("/api/provider").text
    assert s.get("/api/provider").status_code == 403
    monkeypatch.setattr(studio, "MODE", "gemini")
    assert i.get("/api/provider").json()["configured"]
    assert not i.get("/api/provider").json()["liveVerified"]
    monkeypatch.setenv("GEMINI_API_KEY", "")
    assert not i.get("/api/provider").json()["configured"]
    monkeypatch.setattr(db, "PROD", True)
    assert not i.get("/api/health").json()["demo"]
    import subprocess
    import sys

    env = {
        **os.environ,
        "APP_ENV": "production",
        "PROVIDER": "demo",
        "DATABASE_URL": "postgresql+psycopg://offline@localhost/guard_test",
    }
    result = subprocess.run(
        [sys.executable, "-c", "import auth"], env=env, capture_output=True, check=False
    )
    assert result.returncode and b"Set PROVIDER=gemini" in result.stderr


def test_rate_routes(setup, monkeypatch):
    i, _, _ = setup
    _, m, q, _ = prepare(i)
    monkeypatch.setattr(auth, "_windows", {})
    email = i.get("/api/me").json()["email"]
    for _ in range(20):
        auth.limit(("account", email), 20)
    assert (
        i.post(
            "/api/auth/login", json={"email": email, "password": "samplePass!"}
        ).status_code
        == 429
    )
    with db.Session() as s:
        author = auth.one(s, db.User, email=email).id
    for _ in range(30):
        auth.limit(("generation", author), 30)
    post(
        i,
        f"quizzes/{q}/generate",
        {"materials": [m], "difficulty": "Easy", "count": 1},
        429,
    )


def test_mixed_course_and_unmatched_source(setup, monkeypatch):
    i, _, _ = setup
    course, m, q, _ = prepare(i)
    other = upload(i, create(i), "Routing.pdf")
    local = upload(i, course, "Scheduling.docx")
    data = {"materials": [m, other], "difficulty": "Easy", "count": 1}
    path = f"quizzes/{q}/generate"
    from unittest.mock import Mock

    backend = Mock()
    monkeypatch.setattr(studio, "provider", backend)
    post(i, path, data, 404)
    result = post(i, path, {**data, "materials": [local]}, 422)
    assert "Sampling.docx" in result["detail"]
    backend.generate.assert_not_called()
    assert i.get("/api/sampling").content == (root / "Sampling.docx").read_bytes()


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_hosted_postgres_url(monkeypatch, scheme):
    target = "nexus:example%40value@postgres:5432/edu_test?sslmode=require"
    monkeypatch.setenv("DATABASE_URL", f"{scheme}://{target}")
    assert db.database_url() == "postgresql+psycopg://" + target


@pytest.mark.parametrize("runtime", ["container", "render", "production"])
def test_deployed_database_required(monkeypatch, runtime):
    monkeypatch.setenv("DATABASE_URL", " ")
    monkeypatch.setattr(db, "PROD", runtime == "production")
    monkeypatch.setenv("RENDER", str(runtime == "render").lower())
    monkeypatch.setenv("EDUNEXUS_CONTAINER", "1" if runtime == "container" else "0")
    with pytest.raises(RuntimeError, match="DATABASE_URL is required"):
        db.database_url()


def test_host_database_default_and_invalid_secret(monkeypatch):
    monkeypatch.setattr(db, "PROD", False)
    for key in ("RENDER", "EDUNEXUS_CONTAINER", "DATABASE_URL"):
        monkeypatch.delenv(key, raising=False)
    assert make_url(db.database_url()).port == 55482
    monkeypatch.setenv("DATABASE_URL", "not-a-url-private")
    with pytest.raises(RuntimeError) as err:
        db.database_url()
    assert "not-a-url-private" not in str(err.value)


def test_live_demo_accounts(monkeypatch):
    monkeypatch.setattr(auth, "MODE", "gemini")
    monkeypatch.setenv("DEMO_LOGINS", "1")
    c = TestClient(app)
    assert c.get("/api/health").json() == {
        "ok": True,
        "demo": False,
        "demoLogins": True,
    }
    c.headers["X-Requested-With"] = "EduNexus"
    for email in auth.DEMO_EMAILS:
        assert (
            c.post(
                "/api/auth/signup",
                json={"email": email.upper(), "password": "testonly"},
            ).status_code
            == 409
        )
    monkeypatch.delenv("DEMO_LOGINS")
    assert not auth.demo_logins()
    monkeypatch.setenv("DEMO_LOGINS", "1")
    monkeypatch.setattr(db, "PROD", True)
    assert not auth.demo_logins()
    with pytest.raises(HTTPException):
        auth.allow_account(SimpleNamespace(email="instructor@demo.test"))


def test_demo_quota_is_atomic(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    from sqlalchemy import delete

    day = db.now().replace(year=2096)
    monkeypatch.setattr(db, "now", lambda: day)
    monkeypatch.setattr(studio, "MODE", "gemini")
    account = SimpleNamespace(email="instructor@demo.test")
    assert studio.provider_for(account).before_request == studio.reserve_demo_request
    assert (
        studio.provider_for(SimpleNamespace(email="private@example.test"))
        is studio.provider
    )

    def reserve(_):
        try:
            studio.reserve_demo_request()
            return 200
        except HTTPException as exc:
            return exc.status_code

    with db.Session.begin() as s:
        s.execute(delete(db.DemoUsage).where(db.DemoUsage.day == day.date()))
    with ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = list(pool.map(reserve, range(55)))
    assert outcomes.count(200) == 50
    assert outcomes.count(429) == 5
    with db.Session() as s:
        assert s.get(db.DemoUsage, day.date()).requests == 50
    day += timedelta(days=1)
    with db.Session.begin() as s:
        s.execute(delete(db.DemoUsage).where(db.DemoUsage.day == day.date()))
    assert reserve(0) == 200


@pytest.mark.parametrize("name", ["NormalForms.doc", "Sampling.doc"])
def test_standalone_doc(name, monkeypatch):
    import io

    import olefile

    from fixtures import lessons, lines
    from ingest import parse

    monkeypatch.setenv("EDUNEXUS_CONTAINER", "1")
    monkeypatch.delenv("DOC_JOBS", raising=False)
    raw = (root / name).read_bytes()
    expected = lessons.get(name, lines)
    assert parse(raw, name) == [
        [f"Paragraph {i}", t] for i, t in enumerate(expected, 1)
    ]
    for field, value in [(10, bytes([0, 1])), (0x1A2, bytes([255]) * 4)]:
        stream = io.BytesIO(raw)
        with olefile.OleFileIO(stream, write_mode=True) as ole:
            doc = bytearray(ole.openstream("WordDocument").read())
            doc[field : field + len(value)] = value
            ole.write_stream("WordDocument", bytes(doc))
        with pytest.raises(HTTPException) as err:
            parse(stream.getvalue(), name)
        assert err.value.status_code == 422
