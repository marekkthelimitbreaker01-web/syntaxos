"""Only operate on a private fake HDA tree."""
from pathlib import Path
import subprocess
import tempfile

settings = Path("packaging/system/settings")
knobs = [line.split(" = ")[0] for line in (settings / "70-syntax.conf").read_text().splitlines()
         if line and not line.startswith("#")]
assert sorted(knobs) == ["vm.dirty_background_ratio", "vm.dirty_ratio", "vm.page-cluster", "vm.vfs_cache_pressure"]
rt = Path("daemon/src/main.rs").read_text()
assert all(key not in rt for key in knobs + ["queue/scheduler", "snd_hda_intel"])
for file in settings.iterdir():
    for token in ("scaling_governor", "energy_performance_preference", "sched_ext",
                  "ananicy", "gamemode", "game-performance", "cpufreq", "SHADER"):
        assert token not in file.read_text()
print("settings: four unique VM keys / no runtime knob or manager overlap PASS")

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    code = (settings / "syntax-audio").read_text()
    for path in ("/sys/module/snd_hda_intel/parameters/power_save", "/run/udev/syntax-hda",
                 "/sys/class/power_supply"):
        assert code.count(path) == 1
        code = code.replace(path, tmp + "/" + path.split("/")[-1])
    assert "/sys/" not in code and "/run/" not in code
    knob = root / "power_save"
    knob.write_text("7\n")

    def check(value):
        subprocess.run(["sh", "-c", code], check=True)
        assert knob.read_text().strip() == str(value)

    check(7)
    for name in ("AC", "USB"):
        supply = root / "power_supply" / name
        supply.mkdir(parents=True)
        (supply / "type").write_text("Mains\n")
        (supply / "online").write_text("0\n")
    check(7)
    online = supply / "online"
    online.write_text("1\n")
    check(0)
    check(0)
    online.write_text("0\n")
    check(7)
    online.write_text("1\n")
    check(0)
    knob.write_text("4\n")
    online.write_text("0\n")
    check(4)
    print("HDA mock: unknown / battery / multiple supplies / repeated AC / restore / external change PASS")
