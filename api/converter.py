"""Run only inside the network-disabled LibreOffice container."""

import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def convert(data, source="doc", target="docx"):
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        p = d / "profile"
        (p / "user").mkdir(parents=True)
        (
            p / "user/registrymodifications.xcu"
        ).write_text("""<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item>
</oor:items>""")
        file = d / ("lesson." + source)
        file.write_bytes(data)
        proc = subprocess.Popen(
            [
                "soffice",
                "-env:UserInstallation=" + p.as_uri(),
                "--headless",
                "--norestore",
                "--nodefault",
                "--nolockcheck",
                "--convert-to",
                target,
                "--outdir",
                td,
                str(file),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env={"HOME": td, "PATH": os.environ["PATH"], "SAL_DISABLE_OPENCL": "1"},
        )
        try:
            proc.wait(timeout=18)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            raise
        result = d / ("lesson." + target)
        if result.stat().st_size > 10485760:
            raise ValueError()
        return result.read_bytes()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.stdout.buffer.write(convert(sys.stdin.buffer.read(), *sys.argv[1:]))
    else:
        while True:
            for f in Path("/jobs").glob("*/ready.doc"):
                try:
                    raw = convert(f.read_bytes())
                except (OSError, ValueError, subprocess.SubprocessError):
                    raw = b""
                try:
                    f.unlink()
                    tmp = f.with_name("pending")
                    tmp.write_bytes(raw)
                    tmp.rename(f.with_name("output"))
                except FileNotFoundError:
                    pass
            for d in Path("/jobs").glob("job-*"):
                if d.exists() and time.time() - d.stat().st_mtime > 300:
                    shutil.rmtree(d, ignore_errors=True)
            time.sleep(0.25)
