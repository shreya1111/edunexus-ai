import os
import random
from datetime import timedelta
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException
from sqlalchemy.engine import make_url

os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL", "postgresql+psycopg://nexus:devonly@127.0.0.1:55482/nexus_test"
)
assert make_url(os.environ["DATABASE_URL"]).database.endswith("_test")
os.environ["PROVIDER"] = "demo"
import db
import auth
import courses
import studio
import assessment
import provider
from main import app
from fixtures import root


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(courses, "STORE", tmp_path)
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
        {"materials": [m], "difficulty": "Hard", "count": 1, "replace": r["id"]},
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
