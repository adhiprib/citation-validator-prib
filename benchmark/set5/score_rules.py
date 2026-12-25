"""Usage: score_rules.py AUDIT_JSON [-v]. Written before the first run."""
import collections
import json
import pathlib
import sys

key = json.loads((pathlib.Path(__file__).parent / "rules_key.json").read_text(encoding="utf-8"))
res = {r["id"]: r for r in json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))["results"]}
CRITICAL = {"DOI_NOT_REGISTERED", "IDENTIFIER_POINTS_TO_OTHER_WORK", "IDENTIFIERS_DISAGREE"}
table = collections.defaultdict(collections.Counter)
for k in key:
    r = res[k["id"]]
    if "".join(r["raw"].split()) != "".join(k["raw"].split()):
        sys.exit(f"{k['id']}: the extracted list does not line up with the answer key")
    g, s, m = k["group"], r["status"], {x["field"]: x["result"] for x in r["mismatches"]}
    critical, loose = bool({f["code"] for f in r["findings"]} & CRITICAL), set(r.get("unchecked") or []) | set(r.get("unread") or [])
    soft = s == "VERIFIED" or s == "METADATA_MISMATCH" and not critical and set(m.values()) <= {"minor"}
    ok = {"series_wrong": s != "VERIFIED" or "container" in loose, "script_wrong": s != "VERIFIED" or "container" in loose, "artno_wrong": "pages" in m, "cut_wrong": critical,
          "merged": s != "VERIFIED", "cut_right": not critical and m.get("title") == "minor"}.get(g, soft)
    table[g].update(["n", *["as expected"] * ok, s, *["VERIFIED without a note"] * (s == "VERIFIED" and not loose)])
    if "-v" in sys.argv:
        print(g, k["id"], "ok" if ok else "NOT AS EXPECTED", s, sorted(loose), [(x["field"], x["cited"], x["recorded"], x["result"]) for x in r["mismatches"]], [f["code"] for f in r["findings"]], sep=" | ")
for g, c in sorted(table.items()):
    print(f"{g:13}", dict(c))
