"""Usage: score.py AUDIT_JSON. Compares one audit of apa.md with EXPECT in build.py; written before the first result was read."""
import collections
import json
import pathlib
import sys

key = json.loads((pathlib.Path(__file__).parent / "answer_key.json").read_text(encoding="utf-8"))
res = {r["id"]: r for r in json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))["results"]}
CRITICAL = {"DOI_NOT_REGISTERED", "IDENTIFIER_POINTS_TO_OTHER_WORK", "IDENTIFIERS_DISAGREE"}
table, rows = collections.defaultdict(collections.Counter), []
for k in key:
    r = res[k["id"]]
    if "".join(r["raw"].split()) != "".join(k["raw"].split()):
        sys.exit(f"{k['id']}: the extracted list does not line up with the answer key")
    s, codes, m = r["status"], {f["code"] for f in r["findings"]}, {x["field"]: x["result"] for x in r["mismatches"]}
    critical = bool(codes & CRITICAL)
    g = k["group"]
    ok = {"cut_right": not critical and "title" in m, "cut_wrong": critical, "merged": s != "VERIFIED", "swapped": s != "VERIFIED", "artno_wrong": "pages" in m,
          "event_wrong": "container" in m, "no_journal": not critical and ("container" in m or any("JOURNAL" in c or "CONTAINER" in c for c in codes)), "artno": s == "VERIFIED",
          "artno_range": not critical and s in ("VERIFIED", "METADATA_MISMATCH") and "conflict" not in m.values() and "major" not in m.values(),
          "event_right": s == "VERIFIED" or s == "METADATA_MISMATCH" and not critical and set(m.values()) <= {"minor"}}[g]
    table[g]["n"] += 1
    table[g]["as expected"] += ok
    table[g][s] += 1
    rows.append((g, k["id"], ok, s, sorted(codes), r["mismatches"], r["reason"]))
for g, c in table.items():
    print(f"{g:12}", dict(c))
if "-v" in sys.argv:
    for x in sorted(rows, key=lambda x: (x[2], x[0])):
        print(*x[:5], [(m["field"], m["cited"], m["recorded"], m["result"]) for m in x[5]], x[6][:160], sep=" | ")
