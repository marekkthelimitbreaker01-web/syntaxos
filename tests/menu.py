"""No actual WM, power, installer, lock or audio commands."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess as sp

with TemporaryDirectory() as tmp:
    root = Path(tmp)
    generated = root / ".config/syntaxos/generated"
    generated.mkdir(parents=True)
    (generated / "Xresources").write_text("XTerm*background: #111214\n")
    log = root / "log"

    def stub(name, body):
        tool = root / name
        tool.write_text("#!/bin/sh\nset -eu\n"+body+"\n")
        tool.chmod(0o755)

    stub("rofi", r'''if [ "$1" = -dmenu ]; then
    IFS= read -r first
    case "$first" in
        Apps) echo "$CHOICE" ;;
        Cancel|slate) echo "$SECOND" ;;
        *) exit 5 ;;
    esac
else
    echo "rofi $*" >> "$LOG"
fi''')
    for name in ("i3-msg", "xterm", "systemctl", "syntax-ctl", "i3lock",
                 "syntax-install", "nmtui", "alsamixer"):
        stub(name, f'echo "{name} $*" >> "$LOG"')
    stub("passwd", 'test "$1" = -S\nprintf "player %s date\\n" "$STATUS"')

    def choose(choice, second="", status="NP"):
        log.write_text("")
        env = dict(PATH=tmp, HOME=tmp, LOG=str(log), CHOICE=choice, SECOND=second, STATUS=status)
        sp.run(["scripts/syntax-menu"], env=env, check=True, timeout=3)
        return log.read_text().strip()

    assert choose("Apps") == f"rofi -show drun -theme {generated}/rofi.rasi"
    assert choose("Control Center") == "xterm -name syntax-ctl -e syntax-ctl"
    for name in ("slate", "graphite", "paper"):
        assert choose("Theme", name) == "syntax-ctl theme "+name
    for choice, tool in (("Installer", "syntax-install"), ("Wi-Fi", "nmtui"), ("Audio", "alsamixer")):
        assert choose(choice) == "xterm -e "+tool
    assert choose("Logout") == "i3-msg exit"
    for action, verb in (("Reboot", "reboot"), ("Shutdown", "poweroff")):
        assert not choose(action, "Cancel") and not choose(action)
        assert choose(action, "Confirm") == "systemctl "+verb
    for state in ("NP", "L", ""):
        assert choose("Lock", status=state).startswith("rofi -e Lock unavailable")
    assert choose("Lock", status="P") == "i3lock -c 111214"
    print("menu: launcher / controls / themes / terminal wrappers / lock guard / logout / power confirmation PASS")
