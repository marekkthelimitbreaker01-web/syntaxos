"""Offline checks. Child processes see only test commands."""
import configparser
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile
import tomllib
import xml.etree.ElementTree as ET


def ini(path):
    result = configparser.ConfigParser(interpolation=None)
    result.optionxform = str
    result.read_string(path.read_text())
    return result


plasma = Path("ui/plasma")
theme = plasma / "look-and-feel/org.syntaxos.slate.desktop"
assert not theme.is_symlink() and not any(p.is_symlink() for p in theme.rglob("*"))
metadata = json.loads((theme / "metadata.json").read_text())
assert metadata["KPackageStructure"] == "Plasma/LookAndFeel"
assert metadata["KPlugin"]["Id"] == theme.name
defaults = ini(theme / "contents/defaults")
kde = ini(plasma / "kdeglobals")
kwin = ini(plasma / "kwinrc")
assert kde["KDE"]["LookAndFeelPackage"] == theme.name
for section, key, val in (("General", "ColorScheme", "SyntaxSlate"), ("KDE", "widgetStyle", "Breeze"),
                          ("Icons", "Theme", "breeze-dark")):
    assert defaults["kdeglobals]["+section][key] == kde[section][key] == val
for key in ("blurEnabled", "wobblywindowsEnabled"):
    assert not kwin["Plugins"].getboolean(key) and not defaults["kwinrc][Plugins"].getboolean(key)
for key, family in (("font", "IBM Plex Sans"), ("fixed", "JetBrains Mono")):
    assert kde["General"][key].split(",")[0] == family
assert ini(Path("ui/sddm/10-syntax.conf"))["Theme"]["Current"] == "breeze"
assert ini(Path("ui/sddm/theme.conf.user"))["General"]["background"] == "/usr/share/backgrounds/syntaxos/slate.png"
assert ini(Path("ui/sddm/session.conf"))["Service"]["ExecStartPre"] == "/usr/bin/syntax-session"
print("metadata JSON / no symlinks / defaults / kdeglobals / kwinrc / SDDM INI PASS")
for name in ("slate", "graphite", "paper"):
    tokens = tomllib.loads(Path("ui/themes", name, "theme.toml").read_text())
    scheme = "Syntax"+name.title()
    palette = ini(plasma / "color-schemes" / (scheme+".colors"))
    assert palette["General"]["ColorScheme"] == scheme
    for group, field, token in (("View", "BackgroundNormal", "bg"), ("Window", "BackgroundNormal", "surface"),
                                 ("Button", "BackgroundNormal", "surface_hi"), ("Button", "BackgroundAlternate", "border"),
                                 ("Window", "ForegroundNormal", "text"), ("Window", "ForegroundInactive", "text_dim"),
                                 ("Selection", "BackgroundNormal", "accent")):
        value = bytes(map(int, palette["Colors:"+group][field].split(",")))
        assert "#"+value.hex() == tokens[token]
    css = Path("ui/xfce", scheme+".css").read_text()
    assert all(tokens[key] in css for key in ("bg", "surface", "surface_hi", "text", "accent", "border"))
    print(scheme, "colors INI / TOML / GTK palette PASS")

for path in Path("ui/xfce").glob("*.xml"):
    assert ET.parse(path).getroot().attrib["name"] == path.stem
    print(path, "XML PASS")
panel = Path("ui/xfce/xfce4-panel.xml").read_text()
js = (theme / "contents/layouts/org.kde.plasma.desktop-layout.js").read_text()
for app in ("firefox", "steam", "syntax-ctl"):
    assert app+".desktop" in panel and "applications:"+app+".desktop" in js
assert all(word in panel for word in ("whiskermenu", "thunar.desktop", "xfce4-terminal.desktop"))
assert all(word in js for word in ("org.kde.dolphin.desktop", "org.kde.konsole.desktop", "panel.floating = false"))
packages = Path("archiso/packages.x86_64").read_text().split()
assert not {"plasma-x11-session", "ananicy-cpp"} & set(packages)
assert {"plasma-desktop", "plasma-workspace", "xfce4-session", "xfwm4", "sddm", "networkmanager"} <= set(packages)
print("launchers / sessions / exclusions PASS")

with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    log = home / "log"
    env = dict(HOME=tmp, PATH=tmp, LOG=str(log), DISPLAY=":mock")
    def stub(tool, body):
        path = home / tool
        path.write_text("#!/bin/sh\nset -eu\n"+body+"\n")
        path.chmod(0o755)

    def call(desktop, *args):
        log.write_text("")
        sp.run(args, env=dict(env, XDG_CURRENT_DESKTOP=desktop), check=True, timeout=8)
        return log.read_text().splitlines()

    for name in ("konsole", "xfce4-terminal", "xterm", "plasma-apply-colorscheme",
                 "plasma-apply-wallpaperimage", "xfconf-query"):
        stub(name, f'echo "{name} $*" >> "$LOG"')
    stub("xrandr", 'echo "Screen 0: current"\necho "DP-1 connected primary"\necho "HDMI-1 disconnected"')
    for name in ("syntax-ctl", "syntax-theme"):
        (home / name).symlink_to(Path("daemon/target/release", name).resolve())
    (home / "syntax-desktop-theme").symlink_to(Path("scripts/syntax-desktop-theme").resolve())
    for action in ("syntax-ctl", "syntax-install"):
        assert call("KDE", "scripts/syntax-terminal", action) == ["konsole -e "+action]
        assert call("XFCE", "scripts/syntax-terminal", action) == ["xfce4-terminal -x "+action]
    for name in ("slate", "graphite", "paper"):
        image = home / ".config/syntaxos/generated" / (name+".png")
        calls = call("KDE", "syntax-ctl", "theme", name)
        assert calls == ["plasma-apply-colorscheme Syntax"+name.title(), "plasma-apply-wallpaperimage "+str(image)]
        assert image.is_file()
        calls = call("XFCE", "syntax-ctl", "theme", name)
        assert calls[0].endswith("ThemeName -s Syntax"+name.title())
        assert calls[-1].endswith("monitorDP-1/workspace0/last-image -s "+str(image))
        assert not any("HDMI" in line for line in calls)
    (home / "konsole").unlink()
    (home / "xfce4-terminal").unlink()
    assert call("KDE", "scripts/syntax-terminal", "syntax-ctl") == ["xterm -e syntax-ctl"]
    print("KDE + XFCE theme switches with DISPLAY / terminal fallback PASS")

    script = Path("scripts/syntax-session").read_text()
    for prefix in ("/etc/sddm.conf.d", "/var/lib/sddm", "/run/archiso", "/usr/share/"):
        script = script.replace(prefix, tmp+prefix)
    stub("session", script)
    stub("install", 'while IFS= read -r line; do echo "$line"; done > "$state"')
    stub("id", "exit 1")
    stub("useradd", 'echo "$*" >> "$LOG"')
    state = home / "var/lib/sddm/state.conf"
    env["state"] = str(state)
    live = home / "run/archiso/bootmnt/arch/x86_64/airootfs.sfs"
    autologin = home / "etc/sddm.conf.d/90-syntax-live.conf"
    for path in (state, live, autologin):
        path.parent.mkdir(parents=True)
    for folder, name in (("wayland-sessions", "plasma.desktop"), ("xsessions", "xfce.desktop")):
        path = home / "usr/share" / folder / name
        path.parent.mkdir(parents=True)
        path.touch()
        stub("syntax-check", "echo "+name)
        assert not call("", "session") and not autologin.exists()
        assert state.read_text() == "[Last]\nSession="+str(path)+"\n"
        state.write_text("saved")
        assert not call("", "session") and state.read_text() == "saved"
        state.unlink()
        live.touch()
        assert call("", "session") == ["-m live"]
        assert "Session="+name+"\n" in autologin.read_text()
        live.unlink()
        state.unlink()
        autologin.unlink()
    print("SDDM mock: initial session / preserve choice / live-only autologin PASS")

    state.write_text("saved")
    stub("fc-cache", 'echo "fc-cache $*" >> "$LOG"')
    stub("fc-list", "exit 0")
    assert call("", "session") == ["fc-cache -f"]
    stub("fc-list", "echo Plex")
    assert not call("", "session")
    print("SDDM mock: empty cache rebuilt / populated cache skipped PASS")

for folder, app, icon in (("applications", "ctl", "preferences-system"),
                          ("applications", "install", "system-software-install"),
                          ("i3", "ctl", "preferences-system")):
    assert ini(Path("ui") / folder / f"syntax-{app}.desktop")["Desktop Entry"]["Icon"] == icon
print("desktop icons PASS")
