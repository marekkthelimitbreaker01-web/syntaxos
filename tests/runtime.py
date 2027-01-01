"""Release wrapper integration test. Substitute only three system paths in a disposable build."""
import os
from pathlib import Path
import shutil
import signal
import subprocess as sp
import tempfile
import time


def ready(path):
    for _ in range(300):
        if path.exists():
            return
        time.sleep(.01)
    raise TimeoutError(path)


def script(path, commands):
    path.write_text("#!/bin/sh\n" + commands + "\n")
    path.chmod(0o700)


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    repo = root / "daemon"
    shutil.copytree("daemon", repo, ignore=shutil.ignore_patterns("target"))
    shutil.copytree("profiles", root / "profiles")
    source = repo / "src/main.rs"
    data = source.read_text()
    for old, new in [("/sys/devices/system/cpu/cpufreq", "cpu"),
                     ("/sys/kernel/sched_ext/state", "scx"),
                     ("/run/syntax-rt/state", "shared/state")]:
        assert data.count(old) == 1
        data = data.replace(old, str(root / new))
    source.write_text(data)
    sp.run(["cargo", "build", "--release", "--locked", "--bin", "syntax-rt",
            "--target-dir", str(repo / "target")], cwd=repo, check=True)
    binary = repo / "target/release/syntax-rt"
    (root / "shared").mkdir()
    policy = root / "cpu/policy0"
    policy.mkdir(parents=True)
    governor = policy / "scaling_governor"
    governor.write_text("powersave")
    (policy / "scaling_available_governors").write_text("powersave performance")
    (root / "scx").write_text("disabled")
    scheduler = root / "scheduler"
    script(scheduler, """test "$(readlink /proc/self/fd/0)" = /dev/null || exit 9
trap 'touch stopped; exit 0' TERM
echo $$ > scheduler.pid
touch ready
while true; do sleep .02; done""")
    game = root / "game"
    script(game, 'touch "$1"; exec sleep 12')
    command = [binary, "run", "--no-shader-cap"]
    a = sp.Popen([*command, "--scx", scheduler, "--", game, "first"], cwd=root, stdin=sp.PIPE)
    ready(root / "ready")
    ready(root / "first")
    assert governor.read_text().strip() == "performance"
    b = sp.Popen([*command, "--", game, "second"], cwd=root)
    ready(root / "second")
    a.terminate()
    assert a.wait(timeout=4) == 143
    assert (root / "stopped").exists()
    assert not Path("/proc", (root / "scheduler.pid").read_text().strip()).exists()
    assert governor.read_text().strip() == "performance"
    print("release SIGTERM exit=143 scheduler TERM + reap / stdin null PASS")
    b.send_signal(signal.SIGINT)
    assert b.wait(timeout=4) == 130
    assert governor.read_text().strip() == "powersave"
    print("release concurrent exit=143,130 performance -> powersave PASS")
    script(scheduler, "trap '' TERM\ntouch stuck\nexec sleep 12")
    c = sp.Popen([*command, "--scx", scheduler, "--", game, "third"], cwd=root)
    ready(root / "stuck")
    ready(root / "third")
    start = time.monotonic()
    c.terminate()
    assert c.wait(timeout=4) == 143 and time.monotonic() - start >= .70
    assert governor.read_text().strip() == "powersave"
    print("release SIGTERM restores governor / stuck scheduler escalation PASS")

    # SIGKILL cannot run Drop. End the orphan fixture through its input pipe.
    crashed = sp.Popen([*command, "--", "sh", "-c", "touch running; read line"],
                       cwd=root, stdin=sp.PIPE)
    ready(root / "running")
    crashed.kill()
    assert crashed.wait(timeout=3) == -signal.SIGKILL
    crashed.stdin.close()
    assert governor.read_text().strip() == "performance"
    assert f"{crashed.pid}:" in (root / "shared/state").read_text()
    sp.run([*command, "--", "true"], cwd=root, check=True)
    assert governor.read_text().strip() == "powersave"
    assert (root / "shared/state").read_text().strip() == "pids"
    print("release SIGKILL stale PID pruned / governor restored PASS")

    runtime = root / "xdg"
    runtime.mkdir(mode=0o700)
    shared = root / "shared/state"
    scope = dict(os.environ, XDG_RUNTIME_DIR=str(runtime))
    sp.run([*command, "--", "true"], env=scope, check=True)
    local = runtime / "syntax-rt.state"
    assert not local.exists()
    assert shared.stat().st_mode & 0o777 == 0o660
    shared.parent.rename(root / "backup")
    result = sp.run([*command, "--", "true"], env=scope, capture_output=True, text=True, check=True)
    assert len(result.stderr.splitlines()) == 1 and "shared locking unavailable" in result.stderr
    assert local.read_text().strip() == "pids" and local.stat().st_mode & 0o077 == 0
    (root / "backup").rename(shared.parent)
    print("shared lock priority / XDG fallback + warning PASS")

    script(root / "df", "echo header; echo 'fixture 83886080 0 83886080 0% /'")
    env = dict(os.environ, XDG_CACHE_HOME=tmp, PATH=tmp+":"+os.environ["PATH"])
    keys = ["MESA_SHADER_CACHE_MAX_SIZE", "__GL_SHADER_DISK_CACHE_SIZE",
            "__GL_SHADER_DISK_CACHE_SKIP_CLEANUP", "__GL_SHADER_DISK_CACHE_PATH"]
    for key in keys + ["SteamAppId", "MESA_SHADER_CACHE_DIR"]:
        env.pop(key, None)

    def child(*options, exe="env"):
        out = sp.check_output([binary, "run", *options, "--", exe], cwd=root, env=env, text=True)
        return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)

    assert not set(keys).intersection(child("--no-shader-cap"))
    result = child("--isolate-nv-cache")
    assert [result[k] for k in keys[:2]] == ["12G", str(12 << 30)]
    assert keys[2] not in result
    for gib in (199, 200):
        kb = gib << 20
        script(root / "df", f"echo header; echo 'fixture {kb} 0 {kb} 0% /'")
        assert child().get(keys[2]) == ("1" if gib == 200 else None)
    print("NVIDIA cleanup 80/199/200 GiB PASS")
    alias = root / "a game!?"
    script(alias, 'exec env "$@"')
    other = child("--isolate-nv-cache", exe=alias)[keys[3]]
    assert Path(other).name.startswith("game-a_game__-") and other != result[keys[3]]
    env["SteamAppId"] = "42"
    assert child("--isolate-nv-cache")[keys[3]].endswith("/steam-42")
    env.update(dict(zip(keys, ["3G", "777", "0", "/custom"])))
    assert all(child("--isolate-nv-cache")[k] == env[k] for k in keys)
    print("release shader bytes / opt-out / overrides / executable + AppID isolation PASS")
