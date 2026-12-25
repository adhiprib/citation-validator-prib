"""Set for the title, journal name, article number and event name rules. Reads pool.json, writes apa.md and answer_key.json. Deterministic.

EXPECT was written before the first run. The first six groups are faulty, the rest is genuine or incomplete."""
import json
import pathlib
import random
import re

HERE = pathlib.Path(__file__).parent
rnd = random.Random("20261228-set4")
pool = json.loads((HERE / "pool.json").read_text(encoding="utf-8"))
OLD = {x["title"].lower() for d in ("set1", "set2") for v in json.loads((HERE.parent / d / "pool.json").read_text(encoding="utf-8")).values() for x in v}
N = 6
EXPECT = {
    "cut_right": "cut title, everything else right: title reported, DOI not called another work's",
    "cut_wrong": "cut title under the DOI of another work: DOI reported",
    "merged": "first half of one title and second half of another, no DOI: not VERIFIED",
    "swapped": "halves of the title in reverse order, no DOI: not VERIFIED",
    "artno_wrong": "wrong article number: pages reported",
    "event_wrong": "proceedings paper under the name of another real event: container reported",
    # genuine or incomplete, never "another work"
    "no_journal": "journal name left out, everything else right: the missing name reported, DOI not called another work's",
    "artno": "genuine with an article number: VERIFIED",
    "artno_range": "genuine article number written as a page range 1-n: no major mismatch and not another work",
    "event_right": "genuine proceedings paper: VERIFIED or minor",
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


def plain(x):
    return x["authors"] and all(len(a.split()) < 6 for a in x["authors"]) and x["year"] and x["journal"] and x["doi"] and x["title"].lower() not in OLD and "." not in x["title"]


journal = [x for x in pool["pubmed"] + pool["doaj"] if plain(x) and x["volume"]]
ranged = [x for x in journal if re.fullmatch(r"\d+-\d+", x["pages"] or "") and len(x["title"].split()) >= 10]
number = [x for x in journal if re.fullmatch(r"\d{3,7}", x["pages"] or "")]
event = [x for x in pool["hal"] if plain(x) and re.fullmatch(r"\d+-\d+", (x["pages"] or "").replace(" ", ""))]
for g in (ranged, number, event):
    rnd.shuffle(g)
print(len(ranged), "with a page range,", len(number), "with an article number,", len(event), "proceedings papers")
rows = []


def add(group, x, raw):
    rows.append({"group": group, "expect": EXPECT[group], "title": x["title"], "source": x["url"], "raw": raw})


def take(g):
    return g.pop() if g else None


for _ in range(N):
    if len(ranged) >= 7:
        a, b, c, d, e, f, g = (ranged.pop() for _ in range(7))
        add("cut_right", a, apa(a, title=cut(a["title"])))
        add("cut_wrong", b, apa(b, title=cut(b["title"]), doi=c["doi"]))
        add("merged", d, apa(d, title=cut(d["title"]) + " " + rest(e["title"]), doi=None))
        add("swapped", f, apa(f, title=rest(f["title"]) + " " + cut(f["title"]), doi=None))
        add("no_journal", g, apa(g, journal=None))
    for group, ch in (("artno_wrong", lambda p: str(int(p) + 137)), ("artno", lambda p: p), ("artno_range", lambda p: f"1-{rnd.randint(8, 19)}")):
        x = take(number)
        if x:
            add(group, x, apa(x, pages=ch(x["pages"])))
    x, y = take(event), take(event)
    if x:
        add("event_right", x, apa(x))
    if y:
        other = rnd.choice([z["journal"] for z in pool["hal"] if z["journal"] != y["journal"]])
        add("event_wrong", y, apa(y, journal=other))
rnd.shuffle(rows)
key = [{"id": f"R{n}", **r} for n, r in enumerate(rows, 1)]
(HERE / "apa.md").write_text("\n\n".join(k["raw"] for k in key) + "\n", encoding="utf-8")
(HERE / "answer_key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
