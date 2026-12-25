"""Run the demo against the real services. Not part of pytest: results depend on the network."""
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
WANT = {"R1": "VERIFIED", "R2": "VERIFIED", "R3": "METADATA_MISMATCH", "R4": "NOT_FOUND", "R5": "VERIFIED", "R6": "VERIFIED",
        "R7": "VERIFIED", "R9": "UNVERIFIABLE", "R10": "METADATA_MISMATCH", "R11": "VERIFIED"}
NOTICE = {"R5": "RETRACTED", "R6": "RETRACTED", "R11": "CORRECTED"}

out = pathlib.Path(tempfile.mkdtemp())
subprocess.run([sys.executable, str(ROOT / "scripts/cv.py"), "audit", str(ROOT / "examples/demo_references.md"), "--out", str(out)], check=True)
bad, tested, services = 0, 0, {}
for r in json.loads((out / "audit.json").read_text(encoding="utf-8"))["results"]:
    want = WANT.get(r["id"])
    state = "seen" if not want else "ok" if r["status"] == want else "network" if r["status"] == "ACCESS_ERROR" else "DIFFERENT"
    if state == "ok" and NOTICE.get(r["id"], r["integrity"]["status"]) != r["integrity"]["status"]:
        state = "DIFFERENT"
    bad += state == "DIFFERENT"
    tested += state in ("ok", "DIFFERENT")
    for x in r["search_log"]:
        n = services.setdefault(x["source"], [0, 0])
        n[x["outcome"] == "access error"] += 1
    print(f"{r['id']:4} {state:9} {r['status']:18} {r['integrity']['status']:16} {'; '.join(s['source'] + '=' + s['outcome'] for s in r['search_log'])}")
    for m in r["mismatches"]:
        print(f"     {m['field']}: cited {m['cited']!r}, recorded {m['recorded']!r}")
print("\nservice: answered / failed")
for name, (a, f) in sorted(services.items()):
    print(f"  {name}: {a} / {f}")
print(f"{tested - bad} of {len(WANT)} as expected, {bad} different, {len(WANT) - tested} not testable")
# 1: a result differs. 2: something could not be tested, which is not a pass.
sys.exit(1 if bad else 2 if tested < len(WANT) else 0)
