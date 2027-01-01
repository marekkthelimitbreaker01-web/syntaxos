"""Only stub executables can handle package operations in this test."""
from pathlib import Path
import os
import tempfile
import subprocess

with tempfile.TemporaryDirectory() as temp:
    folder = Path(temp)
    log = folder / "calls"
    for name, body in {
        "pacman-conf": 'echo "/cache path"',
        "df": 'echo header; echo "disk 99999999 0 $FREE 50% /"',
        "pacdiff": 'echo /etc/sample.pacnew; exit "$DIFF"',
        "pacman": 'if [ "$1" = -Qm ]; then exit "$FOREIGN"; fi',
        "paccache": "exit 0",
    }.items():
        tool = folder / name
        tool.write_text('#!/bin/sh\necho "${0##*/} $*" >> "$LOG"\n' + body + '\n')
        tool.chmod(0o700)

    def run(*args, free="41943039", diff="0", foreign="0", status=0):
        log.write_text("")
        env = dict(os.environ, PATH=temp + ":" + os.environ["PATH"], LOG=str(log),
                   FREE=free, DIFF=diff, FOREIGN=foreign)
        r = subprocess.run(["scripts/syntax-maint", *args], env=env, capture_output=True, text=True)
        assert r.returncode == status, (r.returncode, r.stderr)
        calls = log.read_text().splitlines()
        if status:
            assert not any(x.startswith("paccache ") for x in calls)
        else:
            assert "pacdiff -o" in calls and "pacman -Qm" in calls
            assert "df -Pk /cache path" in calls and ".pacnew" in r.stdout
        return calls

    assert run()[-1] == "paccache -d -k1"
    assert run("--dry-run", free="41943040")[-1] == "paccache -d -k2"
    assert run("--apply", free="50000000")[-1] == "paccache -r -k2"
    assert run("--apply", foreign="1")[-1] == "paccache -r -k1"
    print("maintenance mock default / 40 GiB boundary / apply / pacdiff / foreign PASS")
    run("--bad", status=2)
    run("--apply", free="bad", status=1)
    run("--apply", diff="3", status=3)
    run("--apply", foreign="4", status=4)
    print("maintenance invalid input / failed checks block cleanup PASS")
