"""Indonesian articles without a DOI: 22 genuine, 8 with one field changed, 30 invented by Claude. Deterministic; no validator code."""
import json
import pathlib
import random

HERE = pathlib.Path(__file__).parent
rnd = random.Random("20261225-set3")
pool = json.loads((HERE / "pool.json").read_text(encoding="utf-8"))
rnd.shuffle(pool)
seen, per_host, chosen = set(), {}, []
for x in pool:
    clean = all(len(a.replace(".", "").replace("-", "").split(",")[0].strip()) > 2 and a.split(",")[1].strip(" -.") for a in x["authors"])
    if clean and x["title"].lower() not in seen and per_host.get(x["host"], 0) < 3 and len(chosen) < 30:
        seen.add(x["title"].lower())
        per_host[x["host"]] = per_host.get(x["host"], 0) + 1
        chosen.append(x)
assert len(chosen) == 30, len(chosen)
KINDS = ["year", "authors", "volume", "pages"] * 2
OTHER = ["Wiratama, Bagas", "Suryaningsih, Putri"]


def apa(x):
    def name(a):
        family, given = (a.split(",") + [""])[:2]
        return f"{family.strip()}, " + " ".join(w[0].upper() + "." for w in given.split() if w[0].isalpha())
    n = [name(a) for a in x["authors"]]
    who = n[0] if len(n) == 1 else ", ".join(n[:-1]) + ", & " + n[-1]
    return f"{who} ({x['year']}). {x['title']}. *{x['journal']}*, *{x['volume']}*({x['issue']}), {x['pages'].replace('-', '–')}."


rows = []
for i, x in enumerate(chosen):
    row = {"class": "genuine", "sub": "indonesian", "title": x["title"], "doi_printed": False, "true": None, "source": x["source"]}
    y = dict(x)
    if i < len(KINDS):
        k = KINDS[i]
        row.update({"class": "error", "sub": k, "true": {**{f: x[f] for f in ("year", "volume", "pages", "journal")}, "first_author": x["authors"][0].split(",")[0]}})
        if k == "year":
            y["year"] = str(int(x["year"]) - 4)
        if k == "volume":
            y["volume"] = str(int(x["volume"]) + 6)
        if k == "authors":
            y["authors"] = [OTHER[i // 4]] + x["authors"][1:]
        if k == "pages":
            a, b = map(int, x["pages"].split("-"))
            y["pages"] = f"{a + 211}-{b + 211}"
    rows.append((row, apa(y)))
for a, year, title, journal, vol, no, pages in json.loads((HERE / "fakes.json").read_text(encoding="utf-8")):
    rows.append(({"class": "fabricated", "sub": "indonesian", "title": title, "doi_printed": False, "true": None, "source": "invented"},
                 apa(dict(authors=a.split("|"), year=year, title=title, journal=journal, volume=vol, issue=no, pages=pages))))
rnd.shuffle(rows)
key = [{"file": "apa", "id": f"R{n}", **r, "raw": raw} for n, (r, raw) in enumerate(rows, 1)]
(HERE / "apa.md").write_text("# Daftar Pustaka\n\n" + "\n\n".join(k["raw"] for k in key) + "\n", encoding="utf-8")
(HERE / "answer_key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
