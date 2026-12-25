"""Run the demo against the real services. Not part of pytest: results depend on the network."""
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
WANT = {"R1": "VERIFIED", "R2": "VERIFIED", "R3": "METADATA_MISMATCH", "R4": "NOT_FOUND", "R5": "VERIFIED", "R6": "VERIFIED",
        "R7": "VERIFIED", "R9": "UNVERIFIABLE", "R10": "METADATA_MISMATCH", "R11": "VERIFIED"}

out = pathlib.Path(tempfile.mkdtemp())
subprocess.run([sys.executable, str(ROOT / "scripts/cv.py"), "audit", str(ROOT / "examples/demo_references.md"), "--out", str(out)], check=True)
bad = 0
for r in json.loads((out / "audit.json").read_text(encoding="utf-8"))["results"]:
    want = WANT.get(r["id"])
    state = "seen" if not want else "ok" if r["status"] == want else "network" if r["status"] == "ACCESS_ERROR" else "DIFFERENT"
    bad += state == "DIFFERENT"
    print(f"{r['id']:4} {state:9} {r['status']:18} {r['integrity']['status']:16} {'; '.join(s['source'] + '=' + s['outcome'] for s in r['search_log'])}")
    for m in r["mismatches"]:
        print(f"     {m['field']}: cited {m['cited']!r}, recorded {m['recorded']!r}")
sys.exit(bool(bad))
