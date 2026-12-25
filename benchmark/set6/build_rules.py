"""Set for the rules on names, article numbers and titles, from the same draw as the general lists. Writes rules.md and rules_key.json. Deterministic.
Run ../build.py set6 first: works in the general lists are left out here. EXPECT was written before the first run."""
import json
import pathlib
import random
import re

HERE = pathlib.Path(__file__).parent
rnd = random.Random("20261230-rules")
pool = json.loads((HERE / "pool.json").read_text(encoding="utf-8"))
extra = json.loads((HERE / "series.json").read_text(encoding="utf-8"))
groups = lambda p: p.values() if isinstance(p, dict) else [p]
OLD = {x["title"].lower() for d in ("set1", "set2", "set3", "set4", "set5") for v in groups(json.loads((HERE.parent / d / "pool.json").read_text(encoding="utf-8"))) for x in v}
OLD |= {k["title"].lower() for k in json.loads((HERE / "answer_key.json").read_text(encoding="utf-8"))}
OLD |= {x["title"].lower() for v in json.loads((HERE.parent / "set5/series.json").read_text(encoding="utf-8")).values() for x in v}
# group: (number, faulty, expectation)
EXPECT = {
    "series_wrong": (9, True, "paper from a proceedings series under the name of another real event: not VERIFIED, or the name listed as unchecked"),
    "script_wrong": (8, True, "another real journal in Latin letters, record with the journal in another script: not VERIFIED, or the name listed as unchecked"),
    "artno_wrong": (8, True, "no issue, wrong article number: pages reported"),
    "cut_wrong": (5, True, "cut title under the DOI of another work: DOI reported"),
    "merged": (5, True, "first half of one title and second half of another, no DOI: not VERIFIED"),
    "series_right": (9, False, "genuine paper from a proceedings series, cited with the event: VERIFIED or minor"),
    "script_right": (8, False, "genuine, journal in another script: VERIFIED or minor"),
    "artno_right": (6, False, "genuine, no issue, article number: VERIFIED or minor"),
    "cut_right": (5, False, "cut title, everything else right: title reported as minor, DOI not called another work's"),
}


def name(a, src):
    if src == "pubmed" and re.search(r" [A-Z]{1,4}$", a):
        fam, giv = a.rsplit(" ", 1)
        return f"{fam}, " + " ".join(c + "." for c in giv)
    w = a.replace(".", ". ").split()
    return f"{w[-1]}, " + " ".join(p[0].upper() + "." for p in w[:-1] if p[0].isalpha())


def apa(x, **ch):
    x = {**x, **ch}
    n = [name(a, x["src"]) for a in x["authors"]]
    if len(n) > 20:
        n = n[:19] + ["... " + n[-1]]
        who = ", ".join(n)
    else:
        who = n[0] if len(n) == 1 else ", ".join(n[:-1]) + ", & " + n[-1]
    vol = f"*{x['volume']}*" + (f"({x['issue']})" if x["issue"] else "") if x["volume"] else ""
    tail = ", ".join(p for p in (f"*{x['journal']}*" if x["journal"] else "", vol, (x["pages"] or "").replace("-", "–")) if p)
    return f"{who} ({x['year']}). {x['title']}. {tail}." + (f" https://doi.org/{x['doi']}" if x["doi"] else "")


def cut(t, share=0.55):
    w = t.split()
    return " ".join(w[:max(5, round(len(w) * share))]).rstrip(",:;-")


def rest(t, share=0.55):
    w = t.split()
    return " ".join(w[max(5, round(len(w) * share)):])


fresh = lambda x: x["authors"] and all(len(a.split()) < 6 for a in x["authors"]) and x["year"] and x["journal"] and x["doi"] and x["title"].lower() not in OLD
journal = [x for x in pool["pubmed"] + pool["doaj"] if fresh(x) and x["volume"]]
number = [x for x in journal if re.fullmatch(r"\d{3,7}", x["pages"] or "")]
ranged = [x for x in journal if re.fullmatch(r"\d+-\d+", x["pages"] or "") and len(x["title"].split()) >= 9]
series = [x for x in extra["series"] if fresh(x)]
script = [{**x, "doi": re.sub("^https?://doi.org/", "", x["doi"])} for x in extra["script"] if fresh(x) and re.search("[A-Za-z]{4}", x["title"][:9])]
for g in (number, ranged, series, script):
    rnd.shuffle(g)
print({"number": len(number), "ranged": len(ranged), "series": len(series), "script": len(script)})
events, latin = sorted({x["journal"] for x in series}), sorted({x["journal"] for x in journal})
rows = []


def fill(group, source, make):
    for _ in range(EXPECT[group][0]):
        if source:
            x = source.pop()
            rows.append({"group": group, "faulty": EXPECT[group][1], "expect": EXPECT[group][2], "title": x["title"], "source": x["url"], "raw": make(x)})


series_vol = lambda x: {"volume": x["hal_volume"], "pages": re.sub(r"\s", "", x["pages"])}
other = lambda names, x: rnd.choice([n for n in names if n != x["journal"]])
fill("series_wrong", series, lambda x: apa(x, journal=other(events, x), **series_vol(x)))
fill("series_right", series, lambda x: apa(x, **series_vol(x)))
fill("script_wrong", script, lambda x: apa(x, journal=other(latin, x)))
fill("script_right", script, lambda x: apa(x))
fill("artno_wrong", number, lambda x: apa(x, issue=None, pages=str(int(x["pages"]) + 137)))
fill("artno_right", number, lambda x: apa(x, issue=None))
donors = ranged[:5]
del ranged[:5]
fill("cut_wrong", ranged, lambda x: apa(x, title=cut(x["title"]), doi=rnd.choice(donors)["doi"]))
fill("merged", ranged, lambda x: apa(x, title=cut(x["title"]) + " " + rest(rnd.choice(donors)["title"]), doi=None))
fill("cut_right", ranged, lambda x: apa(x, title=cut(x["title"])))
rnd.shuffle(rows)
key = [{"id": f"R{n}", **r} for n, r in enumerate(rows, 1)]
(HERE / "rules.md").write_text("\n\n".join(k["raw"] for k in key) + "\n", encoding="utf-8")
(HERE / "rules_key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
