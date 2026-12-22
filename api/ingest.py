"""Bounded file parser. Isolate native PDF and Word parsing from the app process."""

import io
import json
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from fastapi import HTTPException

LIMIT = 10 * 1024 * 1024
STORE = Path(os.getenv("UPLOAD_DIR", "uploads"))


def word(data):
    from defusedxml.ElementTree import fromstring
    from docx import Document

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if (
            len(z.infolist()) > 1200
            or sum(i.file_size for i in z.infolist()) > 32000000
        ):
            raise ValueError()
        for name in z.namelist():
            if "vbaproject" in name.lower():
                raise ValueError()
            if name.endswith((".xml", ".rels")):
                fromstring(z.read(name))
    for i, p in enumerate(Document(io.BytesIO(data)).paragraphs, 1):
        if i > 3000:
            raise ValueError()
        yield f"Paragraph {i}", p.text


def legacy(data):
    import olefile

    with olefile.OleFileIO(io.BytesIO(data)) as f:
        if not f.exists("WordDocument") or any(
            k.lower() in ["vba", "macros", "objectpool"]
            for path in f.listdir()
            for k in path
        ):
            raise ValueError()
        flags = int.from_bytes(f.openstream("WordDocument").read(12)[10:12], "little")
        if flags & 0x8100:
            raise ValueError()
        if os.getenv("EDUNEXUS_CONTAINER") == "1" and not os.getenv("DOC_JOBS"):
            from doc_binary import paragraphs

            yield from paragraphs(f, flags)
            return
    yield from word(convert_legacy(data))


def convert_legacy(data):
    spool = os.getenv("DOC_JOBS")
    if not spool:
        return subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "-i",
                "--network=none",
                "--read-only",
                "--tmpfs",
                "/tmp:rw,size=192m",
                "--memory=512m",
                "--pids-limit=128",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "edunexus-converter",
                "python",
                "/converter.py",
                "doc",
                "docx",
            ],
            input=data,
            capture_output=True,
            timeout=26,
            check=True,
        ).stdout
    with tempfile.TemporaryDirectory(dir=spool, prefix="job-") as td:
        d = Path(td)
        (d / "input").write_bytes(data)
        (d / "input").rename(d / "ready.doc")
        for _ in range(110):
            time.sleep(0.2)
            if (d / "output").exists():
                return (d / "output").read_bytes()
    raise TimeoutError()


def extract(data, kind):
    if kind == ".pdf" and data.startswith(b"%PDF-"):
        import pymupdf

        doc = pymupdf.open(stream=data, filetype="pdf")
        if not doc.is_pdf or doc.needs_pass or len(doc) > 200:
            raise ValueError()
        parts = ((f"Page {i}", p.get_text()) for i, p in enumerate(doc, 1))
    elif kind == ".docx" and data.startswith(b"PK\x03\x04"):
        parts = word(data)
    elif kind == ".doc" and data.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
        parts = legacy(data)
    else:
        raise ValueError()
    result = []
    length = 0
    for location, raw in parts:
        text = " ".join(raw.replace("\x00", " ").split())
        length += len(text)
        if length > 360000:
            raise ValueError()
        while text:
            n = text.rfind(" ", 0, 1600) if len(text) > 1600 else len(text)
            if n <= 0:
                n = 1600
            result.append([location, text[:n]])
            text = text[n:].strip()
    return result


def parse(data, name):
    kind = Path(name).suffix.lower()
    if not data or len(data) > LIMIT:
        raise HTTPException(413, "Choose a nonempty file up to 10 MB.")
    if kind not in [".doc", ".pdf", ".docx"]:
        raise HTTPException(422, "Choose PDF, DOC or DOCX.")
    try:
        out = subprocess.run(
            [sys.executable, __file__, kind],
            input=data,
            capture_output=True,
            check=True,
            timeout=35,
            env={
                k: v
                for k, v in os.environ.items()
                if k.upper()
                in {
                    "PATH",
                    "SYSTEMROOT",
                    "TEMP",
                    "TMP",
                    "HOME",
                    "USERPROFILE",
                    "APPDATA",
                    "LOCALAPPDATA",
                    "DOC_JOBS",
                    "EDUNEXUS_CONTAINER",
                    "DOCKER_HOST",
                    "DOCKER_CONTEXT",
                    "LANG",
                }
            },
        )
        parts = json.loads(out.stdout)
    except (ValueError, OSError, subprocess.SubprocessError):
        raise HTTPException(
            422,
            "Cannot read this file. Remove encryption or macros, check the format and keep within 200 pages or 3,000 paragraphs. Try exporting to PDF or DOCX.",
        )
    if not parts:
        raise HTTPException(
            422, "No readable text. Run OCR on scanned pages and upload again."
        )
    return parts


if __name__ == "__main__":
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
        resource.setrlimit(resource.RLIMIT_AS, (1800000000, 1800000000))
    print(json.dumps(extract(sys.stdin.buffer.read(), sys.argv[1])))
