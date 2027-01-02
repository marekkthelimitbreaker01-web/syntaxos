"""Offline ABBA. No games or graphics devices."""
import os
from pathlib import Path
import subprocess
import tempfile

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    def stub(name, text):
        p = root / name
        p.write_text("#!/bin/sh\nset -eu\n" + text)
        p.chmod(0o755)

    stub("syntax-rt", 'test "$1" = status; echo "sched_ext $SIDE"')
    for side in "AB":
        stub(side, f'export SIDE={side}; exec "$@"')
    stub("mangohud", "exec python3 - \"$@\" <<'MOCK'\n" + '''import os,sys
from pathlib import Path
assert sys.argv[1:] == ["game","two words","$HOME"]
cfg = dict(k.split("=",1) for k in os.environ["MANGOHUD_CONFIG"].split(","))
d = Path(cfg.pop("output_folder"))
assert cfg == dict(autostart_log="10",log_duration="65",log_interval="0")
assert os.environ["SIDE"] == d.name[0]
with (d.parent/"trace").open("a") as f: print(d.name,file=f)
mode = os.environ["MODE"]
(d/"game_summary.csv").touch()
if mode == "missing": sys.exit()
if mode == "error": sys.exit(3)
if mode == "extra": (d/"extra.csv").touch()
ms = 19 if d.name.startswith("B") and mode == "keep" else 20
text = "frametime\\n" + (str(ms)+"\\n")*(5 if mode=="short" else 3500)
(d/"game.csv").write_text(("" if mode=="duplicate" else d.name+"\\n")+text)
''' + "MOCK\n")
    for mode, code in [('keep',0),('revert',1),('short',2),('duplicate',2),
                       ('missing',2),('extra',2),('error',2),('reuse',2)]:
        out = root / ('keep' if mode == 'reuse' else mode)
        p = subprocess.run(['scripts/syntax-bench',out,'A','B','--','game','two words','$HOME'],
                           env=dict(os.environ, PATH=tmp+':'+os.environ['PATH'], MODE=mode),
                           capture_output=True,text=True)
        assert p.returncode == code, (mode,p)
        if mode in ('keep','revert','short','duplicate'):
            assert (out/'trace').read_text().split() == ['A1','B1','B2','A2']
            for run in ['A1','B1','B2','A2']:
                meta = (out/run/'status.txt').read_text()
                assert os.uname().release in meta and 'sched_ext '+run[0] in meta
                assert meta.count("autostart_log=") == 1
            verdict = (out/'verdict.txt').read_text()
            if code != 2:
                assert verdict.count("sha256=") == 4
            assert verdict.endswith(('KEEP','REVERT','INVALID')[code]+'\n') and verdict in p.stdout
        print(f'ABBA {mode} exit={code} PASS')
