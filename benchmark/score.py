"""Score audit.json files against answer_key.json. The rules were written before the first audit; see README.md."""
import collections
import json
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).parent / sys.argv[1]
out = pathlib.Path(sys.argv[2])
FIELD = {"year": "year", "authors": "authors", "container": "container", "near_journal": "container", "volume": "volume", "pages": "pages"}
CRITICAL = {"DOI_NOT_REGISTERED", "IDENTIFIER_POINTS_TO_OTHER_WORK", "IDENTIFIERS_DISAGREE"}


def verdict(k, r):
    s, codes = r["status"], {f["code"] for f in r["findings"]}
    if s == "ACCESS_ERROR":
        return "undecided"
    if k["class"] in ("genuine", "retracted"):
        if s == "METADATA_MISMATCH":
            return "minor_note" if not codes & CRITICAL and r["mismatches"] and all(m["result"] == "minor" for m in r["mismatches"]) else "wrong"
        return {"VERIFIED": "right", "NOT_FOUND": "wrong"}.get(s, "undecided")
    if s == "VERIFIED":
        return "wrong"
    if k["class"] == "error":
        if s != "METADATA_MISMATCH":
            return "right" if s == "NOT_FOUND" and codes & CRITICAL else "undecided"
        named = bool(codes & CRITICAL) if k["sub"] == "doi" else any(m["field"] == FIELD[k["sub"]] for m in r["mismatches"])
        return "right" if named else "undecided"
    return "right" if s == "NOT_FOUND" or codes & CRITICAL else "undecided"


def wilson(x, n, z=1.96):
    if not n:
        return "-"
    p, d = x / n, 1 + z * z / n
    m, h = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return f"{max(0, 100 * (m - h) / d):.0f}-{100 * (m + h) / d:.0f}%"


if __name__ == "__main__":
    key = json.loads((HERE / "answer_key.json").read_text(encoding="utf-8"))
    fix = HERE / "corrections.json"  # entries that build.py failed to alter; the answer key itself stays as it was before the run
    dropped = {(c["file"], c["id"]): c["reason"] for c in json.loads(fix.read_text(encoding="utf-8"))} if fix.exists() else {}
    for (f, i), why in dropped.items():
        print("left out:", f, i, why)
    res = {f: {r["id"]: r for r in json.loads((out / f / "audit.json").read_text(encoding="utf-8"))["results"]} for f in {k["file"] for k in key}}
    table, rows, integ = collections.defaultdict(collections.Counter), [], collections.defaultdict(collections.Counter)
    for k in key:
        r = res[k["file"]].get(k["id"])
        if not r or "".join(r["raw"].split()) != "".join(k["raw"].split()):
            sys.exit(f"{k['file']} {k['id']}: the extracted list does not line up with the answer key")
        if (k["file"], k["id"]) in dropped:
            continue
        v = verdict(k, r)
        table[k["class"], "all"][v] += 1
        table[k["class"], k["sub"]][v] += 1
        if k["class"] in ("retracted", "genuine"):
            integ[k["class"]][r["integrity"]["status"]] += 1
        rows.append({**{f: k[f] for f in ("file", "id", "class", "sub", "title", "doi_printed", "source")}, "verdict": v, "status": r["status"], "reason": r["reason"],
                     "findings": [f["code"] for f in r["findings"]], "mismatches": [[m["field"], m["cited"], m["recorded"], m["result"]] for m in r["mismatches"]], "integrity": r["integrity"]["status"]})
    print(f"{'group':34}{'n':>4}{'right':>7}{'minor':>7}{'undec.':>7}{'wrong':>7}  right (95% CI)")
    for g, c in sorted(table.items(), key=lambda x: (x[0][0], x[0][1] != "all", x[0][1])):
        n = sum(c.values())
        print(f"{'/'.join(g):34}{n:>4}{c['right']:>7}{c['minor_note']:>7}{c['undecided']:>7}{c['wrong']:>7}  {100 * c['right'] / n:.0f}% ({wilson(c['right'], n)})")
    print("integrity:", {k: dict(v) for k, v in integ.items()})
    (out / "scored.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
