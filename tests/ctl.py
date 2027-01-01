"""Exercise both command and menu paths without a running desktop."""
import os
from pathlib import Path
import subprocess as sp
import tempfile

ctl = Path("daemon/target/release/syntax-ctl").resolve()
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    log = home / "log"
    env = dict(HOME=tmp, PATH=tmp, DISPLAY=":mock", LOG=str(log))
    for tool in ("syntax-check", "syntax-rt", "syntax-theme", "syntax-x11-session",
                 "syntax-maint", "nmtui", "alsamixer", "wpctl"):
        path = home / tool
        path.write_text(f'#!/bin/sh\necho "{tool} $*" >> "$LOG"\n')
        path.chmod(0o755)

    def run(*args, stdin="", ok=True):
        log.write_text("")
        result = sp.run([ctl, *args], env=env, input=stdin, text=True, capture_output=True, timeout=5)
        assert (result.returncode == 0) == ok, result
        return [line.strip() for line in log.read_text().splitlines()]

    assert run("preflight") == ["syntax-check"]
    assert run("runtime") == ["syntax-rt status"]
    assert run("maintain") == ["syntax-maint --dry-run"]
    assert not run("maintain", "--apply", ok=False)
    for name in ("slate", "graphite", "paper"):
        theme = [f"syntax-theme apply {name} --out {tmp}/.config/syntaxos/generated",
                 "syntax-x11-session --reload"]
        assert run("theme", name) == theme
    assert run(stdin="1\n2\n3\n3\n4\n5\n6\n7\n") == [
        "syntax-check", "syntax-rt status", *theme, "syntax-maint --dry-run", "nmtui", "alsamixer"]
    assert not run()
    (home / "alsamixer").unlink()
    assert run("audio") == ["wpctl status"]
    (home / "nmtui").unlink()
    assert not run("wifi", ok=False)
    assert not run("theme", "../paper", ok=False)
    del env["DISPLAY"]
    assert run("theme", "slate") == ["syntax-theme apply slate"]
    print("syntax-ctl: CLI / menu / dry-run / reload / audio fallback / missing Wi-Fi / EOF PASS")
