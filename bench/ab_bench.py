"""Run: python3 bench/ab_bench.py A1.csv B1.csv B2.csv A2.csv [more ABBA blocks...]
Warm cache before recording. Supply one frametime in ms per frame, not periodic samples.
Each pair must gain 1.5% on the same FPS metric. No metric may lose over 0.5%.
"""
import csv
import hashlib
import io
import math
from pathlib import Path
import statistics
import sys
import tempfile

LABELS = ("avg", "low1", "low0.1", "ft_std_ms")


def metrics(blob):
    rows = csv.reader(io.StringIO(blob.decode("utf-8-sig")), strict=True)
    for row in rows:
        header = [key.strip().lower() for key in row]
        if "frametime" in header:
            break
    else:
        raise ValueError("missing frametime")
    if header.count("frametime") != 1:
        raise ValueError("ambiguous frametime")
    index = header.index("frametime")
    times = []
    for row in rows:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"row {rows.line_num}: column count")
        ms = float(row[index])
        if not math.isfinite(ms) or ms <= 0:
            raise ValueError(f"row {rows.line_num}: invalid frametime")
        times.append(ms)
    if len(times) < 1000 or math.fsum(times) < 60000:
        raise ValueError("need >=60s and >=1000 frames")
    times.sort(reverse=True)

    def fps(divisor):
        count = (len(times) + divisor - 1) // divisor
        return 1000 / statistics.fmean(times[:count])

    return fps(1), fps(100), fps(1000), statistics.pstdev(times)


def compare(paths, report=print):
    if not paths or len(paths) % 4:
        raise ValueError("expected A1 B1 B2 A2 CSV blocks")
    seen = set()
    runs = []
    for i, path in enumerate(paths):
        if Path(path).name.lower().endswith("_summary.csv"):
            raise ValueError("summary CSV is not a frame log")
        data = Path(path).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest in seen:
            raise ValueError("duplicate log")
        seen.add(digest)
        values = metrics(data)
        runs.append(values)
        summary = " ".join(f"{k}={v:.4f}" for k, v in zip(LABELS, values))
        report(f"{'ABBA'[i % 4]} {path} sha256={digest} {summary}")
    winners = set(range(3))
    for i in range(0, len(runs), 4):
        a1, b1, b2, a2 = runs[i:i+4]
        for a, b in ((a1, b1), (a2, b2)):
            for j in range(3):
                if b[j] < a[j] * .995 - 1e-10:
                    return 1
                if b[j] < a[j] * 1.015 - 1e-10:
                    winners.discard(j)
            if b[3] - a[3] > max(.005, .005 * a[3]) + 1e-10:
                return 1
    return 0 if winners else 1


def gate(paths, report=print):
    try:
        return compare(paths, report)
    except (OSError, ValueError, ArithmeticError, csv.Error) as error:
        report(f"invalid: {error}")
        return 2


def self_test():
    with tempfile.TemporaryDirectory() as folder:
        files = [Path(folder) / f"{i}.csv" for i in range(4)]
        for name, pair, expected in [
            ("KEEP", (19, 19), 0), ("REVERT", (19, 20), 1),
            ("regression", (21, 21), 1), ("short", (10, 10), 2),
            ("invalid", ("nan", 19), 2)
        ]:
            for i, ms in enumerate((20, *pair, 20)):
                files[i].write_text(f"metadata\nrun{i}\nfps,frametime\n" + f"0,{ms}\n"*4000)
            code = gate(files, lambda line: None)
            if code != expected:
                raise AssertionError((name, code, expected))
            print(f"{name} exit={code} PASS")
        for i, path in enumerate(files):
            mean, jitter = (21, .200) if i in (0, 3) else (20, .202)
            path.write_text(f"run{i}\nframetime\n" + f"{mean-jitter}\n{mean+jitter}\n"*2000)
        assert gate(files, lambda line: None) == 0
        print("+5% FPS jitter 0.200 -> 0.202 ms KEEP PASS")
        summary = Path(folder) / "run_summary.csv"
        summary.write_bytes(files[0].read_bytes())
        assert gate([summary, *files[1:]], lambda line: None) == 2
        print("summary exit=2 PASS")
        files[1].write_text("frametime\n" + "19.79\n20.21\n"*2000)
        assert gate(files, lambda line: None) == 1
        print("jitter 0.200 -> 0.210 ms REVERT PASS")
        result = metrics(b"frametime\n"+b"20\n"*3996+b"40\n"*4)
        assert math.isclose(result[0], 1000/20.02)
        assert math.isclose(result[1], 1000/22)
        assert result[2] == 25 and math.isclose(result[3], math.sqrt(.3996))
        assert gate(files[:3], lambda line: None) == 2
        assert gate([files[0]]*4, lambda line: None) == 2
        print("metrics/order length/duplicates PASS")


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    else:
        code = gate(sys.argv[1:])
        print(("KEEP", "REVERT", "INVALID")[code])
        sys.exit(code)
