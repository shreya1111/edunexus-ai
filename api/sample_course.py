"""Populate a running LOCAL demo with original material. No external traffic."""

import argparse
from pathlib import Path

import httpx


def load(port, extension):
    root = Path(__file__).resolve().parent.parent / "fixtures"
    file = root / f"Sampling.{extension}"
    title = (
        "Signals and systems"
        if extension == "docx"
        else "Sampling lab (" + extension.upper() + ")"
    )
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}/api/",
        headers={"X-Requested-With": "EduNexus"},
        timeout=50,
        trust_env=False,
    ) as c:

        def request(method, path, **options):
            response = c.request(method, path, **options)
            if not response.is_success:
                raise RuntimeError(
                    f"{path} returned {response.status_code}: {response.text[:200]}"
                )
            return response.json()

        def post(path, **kwargs):
            return request("POST", path, **kwargs)

        if not request("GET", "health")["demo"]:
            raise SystemExit("Only local demo mode is supported")
        user = post(
            "auth/login",
            json={"email": "instructor@demo.test", "password": "LearnHere!24"},
        )
        c.headers["X-CSRF"] = user["csrf"]
        existing = next(
            (
                r
                for r in request("GET", "courses")
                if r["title"] == title and r["published"]
            ),
            None,
        )
        if existing:
            print(title, "already published")
            return
        course = post(
            "courses",
            json={
                "title": title,
                "description": "A demo lesson on sampling rate, aliasing and the Nyquist frequency.",
            },
        )["id"]
        path = f"courses/{course}"
        material = post(
            path + "/materials", files={"file": (file.name, file.read_bytes())}
        )["id"]
        passages = request("GET", f"materials/{material}/passages")
        assert any("Nyquist frequency" in p["text"] for p in passages)
        assert c.get(f"materials/{material}/content").content == file.read_bytes()
        quiz = post(
            path + "/quizzes", json={"title": "Sampling fundamentals", "minutes": 10}
        )["id"]
        base = f"quizzes/{quiz}"
        post(
            base + "/generate",
            json={"count": 3, "materials": [material], "difficulty": "Medium"},
        )
        questions = request("GET", base + "/studio")["questions"]
        assert len(questions) == 3
        for q in questions:
            assert q["quote"] in q["passage"]
            post("questions/" + q["id"] + "/approve", json={"revision": q["revision"]})
        post(base + "/publish", json={"revisions": [q["revision"] for q in questions]})
        post(path + "/publish")
        post("auth/logout")
        print(title, "ready")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8187)
    parser.add_argument("--format", choices=["doc", "docx", "pdf"], default="docx")
    args = parser.parse_args()
    load(args.port, args.format)
