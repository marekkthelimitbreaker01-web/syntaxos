"""Stage into a temporary directory. Never invoke mkarchiso or an X server."""
import os
from pathlib import Path
import stat
import subprocess as sp
import sys
import tempfile


def script(path, body):
    path.write_text("#!/bin/sh\nset -eu\n" + body + "\n")
    path.chmod(0o755)


def fixture(path):
    for sub in ("syslinux", "grub", "airootfs/etc/mkinitcpio.conf.d"):
        (path / sub).mkdir(parents=True)
    (path / "airootfs/etc/shadow").write_text("root:!::::::::\n")
    return path


with tempfile.TemporaryDirectory() as folder:
    tmp = Path(folder)
    base = Path(sys.argv[1]) if len(sys.argv) == 2 else fixture(tmp / "base")
    stage = tmp / "profile"
    root = stage / "airootfs"
    bins = root / "usr/bin"
    sp.run(["sh", "archiso/stage.sh", base, stage], check=True, stdout=sp.DEVNULL)
    assert sp.run(["sh", "archiso/stage.sh", base, stage], capture_output=True).returncode
    assert os.readlink(root / "etc/localtime") == "/usr/share/zoneinfo/UTC"
    for name, value in {"hostname": "syntaxos", "locale.conf": "LANG=C.UTF-8",
                        "vconsole.conf": "KEYMAP=us"}.items():
        config = root / "etc" / name
        assert config.read_text() == value + "\n"
        assert stat.S_IMODE(config.stat().st_mode) == 0o644
    assert (stage / "packages.x86_64").read_text().splitlines().count("xorg-xsetroot") == 1
    print("stage: UTC symlink / hostname / locale / keymap / xorg-xsetroot PASS")
    packages = (stage / "packages.x86_64").read_text().splitlines()
    for package in ("rofi", "networkmanager", "alsa-utils", "xterm", "feh", "i3lock", "gamemode"):
        assert packages.count(package) == 1
    assert not {"ananicy-cpp", "game-performance", "syntax-settings"} & set(packages)
    assert (root / "usr/share/syntaxos/bench/ab_bench.py").read_bytes() == Path("bench/ab_bench.py").read_bytes()
    desktop = root / "usr/share/applications/syntax-ctl.desktop"
    assert desktop.read_bytes() == Path("ui/applications/syntax-ctl.desktop").read_bytes()
    assert (root / "usr/share/licenses/syntax-rt/upstream.md").read_bytes() == Path("docs/upstream.md").read_bytes()
    assert not list(root.rglob("*syntax*.rules"))
    print("stage: launcher / controls / attribution / no optional settings PASS")
    share = root / "usr/share"
    for src in Path("ui/applications").glob("*.desktop"):
        assert (share / "applications" / src.name).read_bytes() == src.read_bytes()
    for name, dest in [("10-syntax.conf", "etc/sddm.conf.d/10-syntax.conf"),
                       ("theme.conf.user", "usr/share/sddm/themes/breeze/theme.conf.user"),
                       ("session.conf", "etc/systemd/system/sddm.service.d/session.conf")]:
        assert (root / dest).read_bytes() == Path("ui/sddm", name).read_bytes()
    for prefix, target in (("display-manager.service", "sddm.service"),
                           ("multi-user.target.wants/NetworkManager.service", "NetworkManager.service")):
        assert os.readlink(root / "etc/systemd/system" / prefix) == "/usr/lib/systemd/system/"+target
    assert not (root / "etc/sddm.conf.d/90-syntax-live.conf").exists()
    for parent in ("look-and-feel", "color-schemes"):
        for src in Path("ui/plasma", parent).rglob("*"):
            if src.is_file():
                dest = share / ("plasma" if parent == "look-and-feel" else "") / src.relative_to("ui/plasma")
                assert not dest.is_symlink() and dest.read_bytes() == src.read_bytes()
    for src in Path("ui/xfce").glob("*.css"):
        assert (share / "themes" / src.stem / "gtk-3.0/gtk.css").read_bytes() == src.read_bytes()
    sp.run([bins / "syntax-theme", "apply", "slate", "--out", tmp / "generated"],
           env=dict(os.environ, HOME=folder, XDG_CONFIG_HOME=folder), check=True)
    assert (share / "backgrounds/syntaxos/slate.png").read_bytes() == (tmp / "generated/wallpaper.png").read_bytes()
    print("stage: Plasma / XFCE / SDDM / NetworkManager / launchers / slate.png PASS")
    checks = {
        "syntax-rt": "daemon/target/release",
        "syntax-theme": "daemon/target/release",
        "syntax-ctl": "daemon/target/release",
        "syntax-check": "daemon/target/release",
        "syntax-session": "scripts",
        "syntax-terminal": "scripts",
        "syntax-desktop-theme": "scripts",
        "syntax-menu": "scripts",
        "syntax-wallpaper": "scripts",
        "syntax-install": "scripts",
        "syntax-bench": "scripts",
        "syntax-maint": "scripts",
        "syntax-x11-session": "scripts",
    }
    for name, directory in checks.items():
        path = bins / name
        assert path.read_bytes() == Path(directory, name).read_bytes()
        assert stat.S_IMODE(path.stat().st_mode) == 0o755
    for dest, src in {
        "usr/lib/sysusers.d/syntax-rt.conf": "syntax-rt.sysusers",
        "usr/lib/tmpfiles.d/syntax-rt.conf": "syntax-rt.tmpfiles",
        "etc/systemd/zram-generator.conf": "zram-generator.conf",
    }.items():
        assert (root / dest).read_bytes() == Path("packaging/system", src).read_bytes()
    assert not list(root.rglob("syntax-rt-cpufreq.service"))
    sp.run(["bash", "-ec", """
        declare -A file_permissions
        source "$1/profiledef.sh"
        for p in "$1"/airootfs/usr/bin/syntax-* "$1"/airootfs/{root,etc/skel}/.xinitrc; do
            key=${p#"$1"/airootfs}
            test "${file_permissions[$key]}" = 0:0:755
        done
    """, "verify", stage], check=True)
    print("stage: 13 executables 0755 / profile modes / sysusers / tmpfiles / ZRAM / no CPU service PASS")
    for home in (root / "root", root / "etc/skel"):
        assert (home / ".config/i3/config").read_bytes() == Path("ui/i3/config").read_bytes()
        for name in ("kdeglobals", "kwinrc"):
            assert (home / ".config" / name).read_bytes() == Path("ui/plasma", name).read_bytes()
        for src in Path("ui/xfce").glob("*.xml"):
            assert (home / ".config/xfce4/xfconf/xfce-perchannel-xml" / src.name).read_bytes() == src.read_bytes()
        assert (home / ".config/autostart/syntax-backdrop.desktop").is_file()
        init = home / ".xinitrc"
        assert "exec /usr/bin/syntax-x11-session" in init.read_text()
        sp.run(["sh", "-n", init], check=True)
    print("stage: root + skel i3 config and .xinitrc PASS")

    mock = tmp / "mock"
    mock.mkdir()
    (mock / "syntax-wallpaper").symlink_to(bins / "syntax-wallpaper")
    log = tmp / "calls"
    home = root / "root"
    generated = home / ".config/syntaxos/generated"
    env = dict(os.environ, HOME=str(home), PATH=str(mock), LOG=str(log),
               THEME=str(bins / "syntax-theme"))
    env.pop("XDG_CONFIG_HOME", None)
    env.pop("DISPLAY", None)
    env.pop("XDG_CURRENT_DESKTOP", None)
    script(mock / "syntax-theme", 'echo "theme $*" >> "$LOG"\nexec "$THEME" "$@"')
    script(mock / "xrdb", 'test -s "$3"\necho "xrdb $*" >> "$LOG"')
    script(mock / "i3", 'echo "i3 $$" >> "$LOG"')

    def run():
        log.write_text("")
        proc = sp.Popen([bins / "syntax-x11-session"], env=env)
        assert proc.wait(timeout=5) == 0
        lines = log.read_text().splitlines()
        assert lines.pop() == f"i3 {proc.pid}"
        return lines

    merge = f"xrdb -nocpp -merge {generated}/Xresources"
    assert run() == [f"theme apply slate --out {generated}", merge]
    for name in ("i3.include", "i3bar.include", "Xresources", "i3status.conf", "rofi.rasi", "wallpaper.png"):
        (generated / name).unlink()
        assert run() == [f"theme apply slate --out {generated}", merge]
        assert (generated / name).is_file()
    sp.run([env["THEME"], "apply", "paper"], env=env, check=True)
    before = (generated / "Xresources").read_bytes()
    assert run() == [merge] and (generated / "Xresources").read_bytes() == before
    print("X11 mock: first login / missing files / preserve theme / xrdb / exec PID PASS")
    script(mock / "xsetroot", 'test "$#" = 2; echo "xsetroot $*" >> "$LOG"')
    script(mock / "fc-list", 'echo fc-list >> "$LOG"; printf "%s" "$FONTS"')
    env["FONTS"] = ""
    paper = "xsetroot -solid #f7f6f2"
    assert run() == [merge, paper]  # fc-cache absent
    script(mock / "fc-cache", 'echo "fc-cache $*" >> "$LOG"')
    assert run() == [merge, "fc-list", "fc-cache -f", paper]
    env["FONTS"] = "IBM Plex Sans\nJetBrains Mono\n"
    assert run() == [merge, "fc-list", paper]
    script(mock / "i3-msg", 'echo "i3-msg $*" >> "$LOG"')
    script(mock / "feh", 'echo "feh $*" >> "$LOG"')
    fill = f"feh --no-fehbg --bg-fill {generated}/wallpaper.png"
    assert run() == [merge, "fc-list", fill]
    log.write_text("")
    sp.run([bins / "syntax-x11-session", "--reload"], env=env, check=True)
    assert log.read_text().splitlines() == [merge, "fc-list", fill, "i3-msg reload"]
    log.write_text("")
    sp.run([env["THEME"], "apply", "paper"], env=dict(env, DISPLAY=":mock"), check=True)
    assert log.read_text().splitlines() == [fill]
    script(mock / "feh", "exit 1")
    assert run() == [merge, "fc-list", paper]
    (mock / "feh").unlink()
    print("feh startup / reload / direct apply / fallback PASS")
    print("X11 mock: theme reload without restarting i3 PASS")
    (mock / "fc-list").unlink()
    assert run() == [merge, paper]
    (mock / "fc-cache").unlink()
    print("X11 mock: empty cache refresh / populated cache skip / missing tools PASS")
    (generated / "Xresources").write_text("XTerm*background: #ZZZZZZ\n")
    assert run() == [merge]
    (generated / "Xresources").unlink()
    assert run() == [f"theme apply slate --out {generated}", merge, "xsetroot -solid #111214"]
    print("X11 mock: paper / invalid color skipped / regenerated slate PASS")
    (mock / "xsetroot").unlink()
    (mock / "xrdb").unlink()
    assert run() == []
    env["XDG_CONFIG_HOME"] = str(tmp / "custom")
    (generated / "i3.include").unlink()
    assert run() == [f"theme apply slate --out {generated}"]
    assert (generated / "i3.include").exists()
    script(mock / "syntax-theme", "exit 9")
    (generated / "i3.include").unlink()
    log.write_text("")
    assert sp.run([bins / "syntax-x11-session"], env=env).returncode == 9
    assert not log.read_text()
    print("X11 mock: no xrdb / custom XDG / render failure stops session PASS")
