"""Offline regression replay for issue #1. No third party test runner required."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
FORMATS = {"csl": "input.json", "ieee": "ieee.txt", "vancouver": "vancouver.txt"}
TARGET = {"invented", "invented_nodoi", "synthetic", "subtitle"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="checkout containing scripts/cv.py")
    parser.add_argument("--expect", choices=["pre_fix", "post_fix"], default="post_fix")
    args = parser.parse_args()
    script = args.repo.resolve() / "scripts/cv.py"
    with (HERE / "expected.csv").open(encoding="utf-8", newline="") as f:
        expected = list(csv.DictReader(f))
    cases = read(HERE / "key.json")
    if len(expected) != 150 or [e["case"] for e in expected] != [k[0] for k in cases]:
        raise ValueError("Expected exactly 150 aligned cases")
    errors = 0
    with tempfile.TemporaryDirectory() as tmp:
        for fmt, name in FORMATS.items():
            out = Path(tmp) / fmt
            cmd = [sys.executable, "-B", str(script), "audit", str(HERE / name), "--offline",
                   "--responses", str(HERE / "responses.json"), "--manual", str(HERE / "manual.json"),
                   "--lang", "id", "--out", str(out)]
            if name.endswith(".txt"):
                cmd.append("--list")
            subprocess.run(cmd, check=True)
            results = read(out / "audit.json")["results"]
            flagged = total = real = 0
            for n, (e, r) in enumerate(zip(expected, results, strict=True), 1):
                if e["id"] != r["id"] or r["id"] != f"R{n}":
                    raise ValueError(f"Unexpected alignment at {fmt} row {n}")
                status = r["status"]
                if e["case"] in TARGET:
                    total += 1
                    flagged += status in {"NOT_FOUND", "METADATA_MISMATCH"}
                if e["case"] in {"real", "real_nodoi"}:
                    real += status == "VERIFIED"
                if status != e[args.expect]:
                    errors += 1
                    print(fmt, r["id"], e["case"], "expected", e[args.expect], "got", status)
            print(f"{fmt}: flagged {flagged}/{total}, verified controls {real}/40")
    print(f"{errors} status differences across the three formats")
    return int(errors != 0)


if __name__ == "__main__":
    sys.exit(main())
