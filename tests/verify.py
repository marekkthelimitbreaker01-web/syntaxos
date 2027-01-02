"""Offline smoke checks. Run from the repository root after cargo build --release."""
import configparser
import os
import re
import shutil
from pathlib import Path
import subprocess
import tempfile
import tomllib
import struct
import zlib

THEME = Path("daemon/target/release/syntax-theme").resolve()
profiles = {p.stem: tomllib.loads(p.read_text()) for p in Path("profiles/gpu").glob("*.toml") if p.stem != "pci-map"}
assert set(profiles) == {"nvidia-"+x for x in ("390xx", "470xx", "580xx", "open")} | {"amd-radv", "intel-hasvk"}
for name, profile in profiles.items():
    assert profile["name"] == name and profile["packages"]
    assert "nvidia-drm.fbdev=1" not in str(profile)
for branch in ("390xx", "470xx"):
    assert profiles["nvidia-"+branch]["session"] == "X11"
    assert profiles["nvidia-"+branch]["desktop"] == "XFCE"
for modern in ("nvidia-open", "amd-radv", "intel-hasvk"):
    assert profiles[modern]["desktop"] == "KDE Plasma" and profiles[modern]["session"] == "Wayland"
fermi = profiles["nvidia-390xx"]
assert fermi["desktop"] == "XFCE" and not fermi["vulkan"]
assert {"linux-lts", "linux-lts-headers", "nvidia-390xx-dkms", "nvidia-390xx-utils",
        "lib32-nvidia-390xx-utils", "nvidia-390xx-settings"} <= set(fermi["packages"])
assert profiles["amd-radv"]["env"]["AMD_VULKAN_ICD"] == "RADV"
assert profiles["intel-hasvk"]["fallbacks"] == ["DXVK 1.10.3", "Proton-Sarek"]
print("6 GPU profiles TOML + policy PASS")

mapping = Path("profiles/gpu/pci-map.toml").read_text()
pci = tomllib.loads(mapping)["pci"]
assert set(pci.values()) == set(profiles)
for key, value in pci.items():
    assert re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{4}", key)
    assert f'"{key}" = "{value}"' in mapping.splitlines()
    assert key.startswith({"amd": "1002:", "intel": "8086:", "nvidia": "10de:"}[value.split("-")[0]])
print(len(pci), "PCI mappings PASS")
config = Path("ui/i3/config").read_text()
assert "bindsym $mod+Escape exec --no-startup-id syntax-menu" in config
assert '[instance="^syntax-ctl$"] floating enable, move position center' in config
assert '[window_type="dialog"] floating enable, move position center' in config
for key in ("space", "d"):
    assert f'bindsym $mod+{key} exec --no-startup-id rofi -show drun -theme "$HOME/.config/syntaxos/generated/rofi.rasi"' in config
assert "bindsym $mod+m exec --no-startup-id xterm -name syntax-ctl -e syntax-ctl" in config
assert "Exec=xterm -name syntax-ctl -e syntax-ctl" in Path("ui/i3/syntax-ctl.desktop").read_text()

def check_png(png, data):
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    cursor = 8
    chunks = {}
    while cursor < len(png):
        size, tag = struct.unpack_from(">I4s", png, cursor)
        start = cursor + 8
        payload = png[start:start+size]
        assert len(payload) == size and tag not in chunks
        assert zlib.crc32(tag+payload) == struct.unpack_from(">I", png, start+size)[0]
        chunks[tag] = payload
        cursor = start+size+4
    assert cursor == len(png) and list(chunks) == [b"IHDR", b"PLTE", b"IDAT", b"IEND"]
    assert struct.unpack(">IIBBBBB", chunks[b"IHDR"]) == (1920, 1080, 8, 3, 0, 0, 0)
    assert chunks[b"PLTE"] == b"".join(bytes.fromhex(data[k][1:]) for k in ("bg", "surface", "surface_hi"))
    stream = chunks[b"IDAT"]
    assert stream[:2] == b"\x78\x01"
    i = 2
    while True:
        last, n, inv = struct.unpack_from("<BHH", stream, i)
        assert last in (0, 1) and 0 < n <= 65535 and inv ^ n == 65535
        i += 5+n
        if last:
            break
    assert i+4 == len(stream)
    pixels = zlib.decompress(stream)
    assert zlib.adler32(pixels) == int.from_bytes(stream[-4:], "big")
    assert len(pixels) == 1921*1080 and set(pixels) == {0, 1, 2}
    assert pixels[::1921] == bytes(1080)
    rows = [pixels[n+1:n+1921] for n in range(0, len(pixels), 1921)]
    assert rows == rows[::-1] and all(row == row[::-1] for row in rows)
    assert all(not any(r) for r in rows[:450])
    assert all(not any(r[:850]) for r in rows)
    assert any(rows[540]) and pixels.count(0) > 0.98 * len(pixels)


with tempfile.TemporaryDirectory() as directory:
    base = Path(directory)
    env = dict(os.environ, HOME=directory, XDG_CONFIG_HOME=str(base / "cfg"))
    env.pop("DISPLAY", None)
    env.pop("XDG_CURRENT_DESKTOP", None)
    out = base / "cfg/syntaxos/generated"

    def apply(name, success=True):
        result = subprocess.run([THEME, "apply", name], env=env, capture_output=True)
        assert (result.returncode == 0) == success, result.stderr

    mock = base / "bin"
    mock.mkdir()
    (mock / "syntax-wallpaper").symlink_to(Path("scripts/syntax-wallpaper").resolve())
    (mock / ".config").symlink_to(base / "cfg", target_is_directory=True)
    for tool, command in {"xsetroot": 'echo "$@"', "i3": "exit 0"}.items():
        stub = mock / tool
        stub.write_text("#!/bin/sh\n" + command + "\n")
        stub.chmod(0o755)
    for name in ("slate", "graphite", "paper"):
        apply(name)
        src = Path("ui/themes", name, "theme.toml").read_text()
        data = tomllib.loads(src)
        check_png((out / "wallpaper.png").read_bytes(), data)
        print(name, "1920x1080 indexed PNG / CRC / stored blocks / Adler / palette / centered mark PASS")
        mode = "light" if name == "paper" else "dark"
        assert data["mode"] == mode
        for app in ("foot", "fuzzel"):
            cfg = configparser.ConfigParser()
            cfg.read(out / (app + ".ini"))
            if app == "foot":
                assert cfg["main"]["initial-color-theme"] == mode
                assert cfg["colors-"+mode]["background"] == data["bg"][1:]
            else:
                assert cfg["colors"]["match"] == cfg["colors"]["selection-match"] == data["accent"][1:]+"ff"
                assert cfg["border"].getint("width") == data["border_width"]
                assert cfg["border"].getint("radius") == data["radius"]
        i3 = (out / "i3.include").read_text()
        for key in ("focused", "unfocused", "focused_inactive", "urgent", "background"):
            assert "client."+key+" " in i3
        assert data["accent"] in (out / "theme.lua").read_text()
        rasi = (out / "rofi.rasi").read_text()
        for token in ("bg", "text", "surface", "accent"):
            assert data[token] in rasi
        assert "width: 35%;" in rasi and "location: center;" in rasi and "anchor: center;" in rasi
        assert f"border-color: {data['accent']};" in rasi
        assert f"border: {data['border_width']}px;" in rasi
        assert f"border-radius: {data['radius']}px;" in rasi
        if shutil.which("rofi"):
            subprocess.run(["rofi", "-rasi-validate", out / "rofi.rasi"], env=env, check=True)
            print(name, "rofi -rasi-validate PASS")
        if shutil.which("i3"):
            subprocess.run(["i3", "-C", "-c", Path("ui/i3/config").resolve()],
                           env=dict(env, HOME=str(mock)), check=True)
            print(name, "i3 -C PASS")
        bar = (out / "i3bar.include").read_text()
        assert "bindsym button3 exec --no-startup-id syntax-menu" in bar
        assert "height 26" in bar and data["surface"] in bar and data["accent"] in bar
        assert (out / "i3status.conf").read_bytes() == Path("ui/i3/i3status.conf").read_bytes()
        resources = (out / "Xresources").read_text()
        assert f"XTerm*background: {data['bg']}" in resources
        assert data["font"]["mono"] in resources
        output = subprocess.check_output(["scripts/syntax-x11-session"],
                                         env=dict(env, PATH=str(mock), HOME=str(mock)), text=True)
        assert output == f"-solid {data['bg']}\n"
        print(name, "TOML + render + xterm + i3bar + xsetroot PASS")

    override = out.parent / "themes/slate/theme.toml"
    override.parent.mkdir(parents=True)
    override.write_text(src.replace("radius = 4", "radius = 0"))
    apply("slate")
    assert "radius=0" in (out / "fuzzel.ini").read_text()
    assert "colors-light" in (out / "foot.ini").read_text()
    override.write_text("invalid")
    apply("slate", False)
    apply("../paper", False)
    (out / "foot.ini").unlink()
    (out / "foot.ini").mkdir()
    apply("paper", False)
    assert not list(out.glob(".foot.ini.*"))
    del env["XDG_CONFIG_HOME"]
    apply("graphite")
    assert (base / ".config/syntaxos/generated/theme.lua").exists()
    print("override / malformed / traversal / temp cleanup / HOME PASS")

site = Path("ui/site/index.html").read_text()
assert all(x not in site.lower() for x in ("<script", "http:", "https:", "gradient("))
assert site.count('<a ') == 4
print("static homepage PASS")
