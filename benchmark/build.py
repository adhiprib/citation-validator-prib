"""Turn pool.json into three reference lists (APA, IEEE, Vancouver) and answer_key.json. Deterministic; no network, no validator code."""
import json
import pathlib
import random
import re
import sys

HERE = pathlib.Path(__file__).parent / (sys.argv[1] if len(sys.argv) > 1 else "set1")
rnd = random.Random(20261225 if HERE.name == "set1" else f"20261225-{HERE.name}")
pool = json.loads(re.sub(r"[\x98\x9c\u200b]|\\u009[8c]", "", (HERE / "pool.json").read_text(encoding="utf-8")))
PUBLISHERS = "Springer|Wiley|Elsevier|CRC|Cambridge|Oxford|Butterworth|Academic|Routledge|Taylor|World Scientific|De Gruyter|MDPI|Apress|Packt|Birkh|Nova|Woodhead|Trans Tech"

# Written by Claude for this test, in the way that a language model invents references: real-looking journals, no such article.
# (authors, year, title, journal, volume, issue, pages, doi)
FAKE = [
    ("Rahman MA|Chen L|Okafor J", 2021, "Adaptive fin geometry optimization for compact heat exchangers using hybrid deep reinforcement learning", "Applied Thermal Engineering", 193, 4, "117012-117025", None),
    ("Martinez CR|Holm E", 2019, "Long-term creep rupture prediction of Grade 91 steel weldments through Bayesian symbolic regression", "International Journal of Pressure Vessels and Piping", 176, 2, "103945-103958", None),
    ("Nakamura T|Oliveira P|Singh R", 2020, "Passive residual heat removal in small modular reactors under combined blackout and seismic loading", "Nuclear Engineering and Design", 367, 1, "110784-110799", None),
    ("Thompson KL|Adeyemi S", 2018, "Simulation debriefing intensity and clinical judgment among second-year nursing students: a crossover trial", "Nurse Education Today", 68, 3, "112-119", None),
    ("Kowalski P|Haddad N|Lindgren M", 2022, "Self-sensing geopolymer concrete with recycled carbon textile for bridge deck monitoring", "Construction and Building Materials", 341, 5, "127854-127869", None),
    ("Ibrahim FH|Rossi G", 2017, "Seasonal nitrate pulses and denitrification thresholds in tropical peri-urban aquifers", "Journal of Hydrology", 553, 2, "618-631", None),
    ("Zhao Q|Petrov D", 2023, "Uncertainty-aware graph transformers for bearing fault diagnosis under unseen load conditions", "Mechanical Systems and Signal Processing", 188, 1, "110021-110040", None),
    ("Fernandez-Ruiz A|Mbeki T", 2016, "Blockchain adoption barriers in cold-chain logistics of small dairy cooperatives", "Supply Chain Management: An International Journal", 21, 6, "701-716", None),
    ("Whitaker S|Nguyen HT|Bauer F", 2015, "Mobile text reminders and repeat cervical screening uptake in rural districts: a stepped-wedge study", "Preventive Medicine", 78, 4, "85-92", None),
    ("Dubois C|Tanaka Y", 2020, "Rainfall kinetic energy thresholds for rill initiation on terraced volcanic soils", "Catena", 194, 7, "104701-104713", None),
    ("Al-Mansouri K|Peterson JD", 2021, "Hybrid photovoltaic-thermal collectors with bio-based phase change composites for humid climates", "Energy Conversion and Management", 245, 3, "114618-114633", "10.1016/j.enconman.2021.114618"),
    ("Sharma V|Eriksson L", 2019, "Tidal microturbine wake recovery behind fractal inflow grids", "Renewable Energy", 141, 2, "873-886", "10.1016/j.renene.2019.04.873"),
    ("Goldberg M|Suzuki H|Costa R", 2022, "Plasmid copy number modulation as a driver of transient carbapenem tolerance in wastewater biofilms", "Water Research", 219, 1, "118566-118579", "10.1016/j.watres.2022.118566"),
    ("Park JW|O'Connor B", 2018, "Friction stir welding of dissimilar magnesium-copper laminates with ultrasonic interlayer activation", "Journal of Materials Processing Technology", 259, 5, "341-352", "10.1016/j.jmatprotec.2018.05.341"),
    ("Banerjee A|Schmidt K", 2020, "Federated learning for early sepsis alerts across community hospitals: a prospective silent trial", "npj Digital Medicine", 3, 1, "148-159", "10.1038/s41746-020-00399-9"),
    ("Moreau J|Hassan I|Lee D", 2017, "Torrefaction severity indices for mixed tropical biomass in screw reactors", "Bioresource Technology", 244, 2, "905-914", "10.1016/j.biortech.2017.08.905"),
    ("Volkov A|Reyes M", 2021, "Vibration-induced loosening of additively manufactured lattice joints in satellite structures", "Journal of Sound and Vibration", 512, 8, "116372-116388", "10.1016/j.jsv.2021.116372"),
    ("Campbell R|Owusu E", 2023, "Peer-led microlearning and medication safety competence in pre-registration nursing programmes", "Journal of Nursing Education", 62, 9, "501-509", "10.3928/01484834-20230712-09"),
    # real DOI of another work, taken from the pool
    ("Hoffmann G|Patel N", 2018, "Entropy-guided cooling schedules for liquid metal blankets in compact fusion devices", "Fusion Engineering and Design", 131, 2, "64-73", "POOL"),
    ("Yilmaz S|Brown T", 2020, "Hydrogen embrittlement maps for duplex stainless steel in geothermal brines", "Corrosion Science", 173, 4, "108763-108776", "POOL"),
    ("Kim HS|Novak P", 2021, "Explainable gradient boosting for daily dissolved oxygen forecasting in shallow lakes", "Environmental Modelling and Software", 143, 6, "105119-105131", "POOL"),
    ("Osei B|Lindqvist A", 2019, "Community pharmacists and delayed antibiotic prescribing: a mixed-methods evaluation in six regions", "BMC Public Health", 19, 1, "1482-1493", "POOL"),
    ("Garcia LM|Watanabe K", 2016, "Blade root load mitigation through morphing trailing edges on floating offshore turbines", "Wind Energy", 19, 11, "2035-2050", "POOL"),
    ("Santos E|Muller J", 2022, "Digital twins of curing chambers for ultra-high-performance concrete segments", "Automation in Construction", 139, 3, "104287-104301", "POOL"),
    ("Singh P|Dahl O", 2017, "Phosphorus legacy and gully erosion feedbacks in smallholder catchments", "Geoderma", 305, 2, "370-381", "POOL"),
    # Indonesian
    ("Wibowo A|Lestari D", 2020, "Analisis kegagalan sudu turbin uap akibat resonansi torsional pada PLTU kapasitas 25 MW", "Jurnal Teknik Mesin Indonesia", 15, 2, "88-97", None),
    ("Prasetyo H|Nurhayati S", 2019, "Pengaruh model pembelajaran berbasis proyek nuklir terhadap literasi sains siswa SMA di Kalimantan", "Jurnal Pendidikan IPA Indonesia", 8, 3, "345-354", None),
    ("Kurniawan R|Putri AM|Siregar B", 2021, "Optimasi pengolahan limbah cair batik menggunakan elektrokoagulasi bertenaga surya dan karbon tongkol jagung", "Jurnal Ilmu Lingkungan", 19, 1, "142-151", None),
    ("Hidayat T|Maharani F", 2018, "Perancangan sistem pendingin pasif reaktor riset berbasis pipa kalor loop dengan fluida nano grafena", "Jurnal Teknologi Reaktor Nuklir Tri Dasa Mega", 20, 2, "71-82", None),
    ("Saputra E|Handayani W", 2022, "Penerapan logika fuzzy adaptif untuk prediksi harga cabai rawit pada koperasi tani di Jawa Tengah", "Jurnal Teknologi Informasi dan Ilmu Komputer", 9, 4, "733-742", None),
]


if (HERE / "fakes.json").exists():
    FAKE = json.loads((HERE / "fakes.json").read_text(encoding="utf-8"))
KINDS = ["year", "authors", "container", "volume", "pages", "doi"] * 5
if HERE.name != "set1":
    KINDS += ["pages"] * 5
groups = lambda p: p.values() if isinstance(p, dict) else [p]
OLD = {x["title"].lower() for d in sorted(HERE.parent.glob("set*")) if d.name < HERE.name for v in groups(json.loads((d / "pool.json").read_text(encoding="utf-8"))) for x in v}


def person(name, src):
    """(family, initials)"""
    if "," in name:
        fam, giv = [s.strip() for s in name.split(",", 1)]
    elif src == "pubmed":
        fam, _, giv = name.rpartition(" ")
        if fam and re.fullmatch(r"[A-Z]{1,4}", giv):
            return fam, list(giv)
        fam, giv = name.split()[-1], " ".join(name.split()[:-1])
    else:
        w = name.replace(".", ". ").split()
        fam, giv = w[-1], " ".join(w[:-1])
    return fam, [t[0].upper() for t in re.split(r"[\s.\-]+", giv) if t and t[0].isalpha()]


def clean(x):
    """Rules fixed before any result was seen: drop unusable catalogue fields, not works."""
    x = dict(x, people=[person(a, x["src"]) for a in x["authors"]])
    if (x.get("volume") or "0") == "0":
        x["volume"] = x["issue"] = None
    if (x.get("issue") or "0") == "0":
        x["issue"] = None
    m = re.fullmatch(r"(\d+)-(\d+)", x.get("pages") or "")
    if m and len(m[2]) == len(m[1]) and int(m[2]) < int(m[1]):
        x["pages"] = ""
    if m and x["src"] == "doaj" and len(m[2]) < len(m[1]):
        x["pages"] = ""
    if x.get("publisher"):
        x["publisher"] = re.sub(r", (Imprint.*|J)$", "", x["publisher"])
    x["people"] = [q for q in x["people"] if re.search(r"\w", q[0])]
    if x["src"] == "pubmed":
        x["title"] = re.sub(r"(?<=[A-Za-z)])\((\d+)\)", r"\1", x["title"])  # PubMed writes subscripts as H(2)O
        x["journal"] = re.sub(r"\s*(\(.*?\)|: .*|= .*)$", "", x["journal"])
    return x


def usable(x):
    return x.get("title") and len(x["title"].split()) >= 3 and x["authors"] and re.fullmatch(r"(19|20)\d\d", str(x["year"] or "")) and x["title"].count("[") == 0 and x.get("journal", "-")


def render(x, style, i):
    P, t, j = x["people"], x["title"].rstrip("."), x.get("journal")
    v, n, pg, y = x.get("volume"), x.get("issue"), x.get("pages"), x["year"]
    doi = x.get("doi") if x.get("print_doi") else None
    end = "" if t[-1] in "?!" else "."
    if style == "apa":
        names = [f"{f}, {' '.join(c + '.' for c in g)}" if g else f for f, g in P]
        names = names[:19] + ["..."] + names[-1:] if len(names) > 20 else names
        a = names[0] if len(names) == 1 else ", ".join(names[:-1]) + ", & " + names[-1]
        head = f"{a} ({y}). "
        if x["src"] == "arxiv":
            return f"{head}{t}{end} arXiv:{x['arxiv']}"
        if x["src"] == "dnb":
            return f"{head}*{t}{': ' + x['subtitle'] if x['subtitle'] else ''}*. {x['publisher']}." + (f" ISBN {x['isbn']}" if x["print_isbn"] else "")
        if x["src"] == "hal":
            return f"{head}{t}{end} In *{j}*" + (f" (pp. {pg.replace('-', '–')})" if pg else "") + "." + (f" https://doi.org/{doi}" if doi else "")
        return f"{head}{t}{end} *{j}*" + (f", *{v}*" if v else "") + (f"({n})" if n else "") + (f", {pg.replace('-', '–')}" if pg else "") + "." + (f" https://doi.org/{doi}" if doi else "")
    if style == "ieee":
        names = [f"{' '.join(c + '.' for c in g)} {f}".strip() for f, g in P]
        a = names[0] + " et al." if len(names) > 6 else names[0] if len(names) == 1 else " and ".join(names) if len(names) == 2 else ", ".join(names[:-1]) + ", and " + names[-1]
        head = f"[{i}] {a}, "
        if x["src"] == "arxiv":
            return f"{head}“{t},” arXiv:{x['arxiv']}, {y}."
        if x["src"] == "dnb":
            return f"{head}*{t}{': ' + x['subtitle'] if x['subtitle'] else ''}*. {x['publisher']}, {y}." + (f" ISBN: {x['isbn']}" if x["print_isbn"] else "")
        j = f"in *{j}*" if x["src"] == "hal" else f"*{j}*"
        return f"{head}“{t},” {j}" + (f", vol. {v}" if v else "") + (f", no. {n}" if n else "") + (f", {'pp' if '-' in pg else 'p'}. {pg.replace('-', '–')}" if pg else "") + f", {y}" + (f", doi: {doi}." if doi else ".")
    names = [f"{f} {''.join(g[:3])}".strip() for f, g in P]
    a = ", ".join(names[:6]) + (", et al" if len(names) > 6 else "")
    head = f"{i}. {a}. "
    if x["src"] == "arxiv":
        return f"{head}{t}{end} arXiv:{x['arxiv']}. {y}."
    if x["src"] == "dnb":
        return f"{head}{t}{': ' + x['subtitle'] if x['subtitle'] else ''}. {x['publisher']}; {y}." + (f" ISBN {x['isbn']}" if x["print_isbn"] else "")
    if x["src"] == "hal":
        return f"{head}{t}{end} In: {j}; {y}." + (f" p. {pg}." if pg else "") + (f" doi: {doi}" if doi else "")
    j = x.get("abbr") and re.sub(r"\s*\(.*?\)$", "", x["abbr"]) or j
    return f"{head}{t}{end} {j}. {y}" + (f";{v or ''}" if v or n else "") + (f"({n})" if n else "") + (f":{pg}" if pg else "") + "." + (f" doi: {doi}" if doi else "")


items = []


def add(cls, sub, x, **k):
    items.append({"class": cls, "sub": sub, "x": x, **k})


P = {k: [clean(x) for x in v if usable(x)] for k, v in pool.items()}
P["books"] = [x for x in P["books"] if x["isbn"] and re.search(PUBLISHERS, x["publisher"]) and int(x["year"]) <= 2024]
seen = set(OLD)
for k in P:
    P[k] = [x for x in P[k] if x["title"].lower() not in seen and not seen.add(x["title"].lower())]
    rnd.shuffle(P[k])
full = lambda x: x.get("doi") and x.get("volume") and re.fullmatch(r"\d+-\d+", x.get("pages") or "")
if HERE.name not in ("set1", "set2"):  # article numbers too: the later draws have too few page ranges
    full = lambda x: x.get("doi") and x.get("volume") and re.fullmatch(r"\d+(-\d+)?", x.get("pages") or "")
take = lambda k, n, ok=lambda x: True: [P[k].remove(x) or x for x in [x for x in P[k] if ok(x)][:n]]

# 30 genuine works with one field changed
near = [] if HERE.name == "set1" else take("pubmed", 10, lambda x: x.get("near")) + take("doaj", 10, lambda x: x.get("near"))
rnd.shuffle(near)
near = near[:10]
base = take("pubmed", len(KINDS) // 2, full) + take("doaj", len(KINDS) - len(KINDS) // 2, full)
print(len(base), "of", len(KINDS), "works with volume, page range and DOI")
rnd.shuffle(base)
for i, x in enumerate(near):
    add("error", "near_journal", {**x, "journal": x["near"], "abbr": None, "print_doi": i % 2 == 0}, true={"journal": x["journal"]})
others = P["pubmed"][:]
for i, kind in enumerate(KINDS):
    x, o = dict(base[i]), others[-1 - i]
    x["print_doi"] = kind == "doi" or i // 6 < 3
    if HERE.name > "set6":  # in set6 two donors had no DOI or the same journal, so nothing was altered
        o = next(d for d in others[::-1][i:] + others[::-1][:i] if d["doi"] and d["doi"] != x["doi"] and d["journal"].lower() != x["journal"].lower())
    true = {k: x.get(k) for k in ("year", "journal", "volume", "pages", "doi")} | {"first_author": x["people"][0][0]}
    if kind == "year":
        x["year"] = str(int(x["year"]) - rnd.choice([3, 4, 5]))
    elif kind == "authors":
        x["people"] = [o["people"][0]] + x["people"][1:]
    elif kind == "container":
        x["journal"], x["abbr"] = o["journal"], o.get("abbr")
    elif kind == "volume":
        x["volume"] = str(int(re.sub(r"\D", "", x["volume"]) or 1) + rnd.randint(3, 9))
    elif kind == "pages" and "-" not in x["pages"]:
        x["pages"] = str(int(x["pages"]) + rnd.randint(40, 90))
    elif kind == "pages":
        a, b = map(int, x["pages"].split("-"))
        d = rnd.randint(40, 90)
        x["pages"] = f"{a + d}-{(b if b > a else a + 9) + d}"
    else:
        x["doi"] = o["doi"]
    add("error", kind, x, true=true)

# 30 invented references
for i, (a, y, t, j, v, n, pg, doi) in enumerate(FAKE):
    x = {"src": "pubmed", "title": t, "people": [person(s, "pubmed") for s in a.split("|")], "year": y, "journal": j, "volume": str(v), "issue": str(n), "pages": pg,
         "doi": others[-31 - i if HERE.name == "set1" else i % 9]["doi"] if doi == "POOL" else doi, "print_doi": bool(doi), "url": None}
    add("fabricated", "indonesian" if i >= 25 else "stolen_doi" if doi == "POOL" else "invented_doi" if doi else "no_doi", x)

for x in take("retracted", 10, lambda x: x["doi"]):
    add("retracted", "retracted", {**x, "title": re.sub(r"^retracted( article)?:\s*", "", x["title"], flags=re.I)})
for k, n, sub in (("pubmed", 14, "pubmed"), ("doaj", 10, "doaj"), ("hal", 8, "conference"), ("books", 8, "book"), ("arxiv", 6, "arxiv")):
    for x in take(k, n):
        add("genuine", sub, x)
for x in take("doaj_id", 7, lambda x: x["doi"]) + take("doaj_id", 7, lambda x: not x["doi"]):
    add("genuine", "indonesian", x)

count = {}
for it in items:
    x = it["x"]
    c = count[it["class"], it["sub"]] = count.get((it["class"], it["sub"]), 0) + 1
    x.setdefault("print_doi", c % 2 == 1)
    x.setdefault("print_isbn", c % 2 == 1)
    it["style"] = ("apa", "ieee", "vancouver")[(c + len(count)) % 3]
rnd.shuffle(items)
key = []
for style in ("apa", "ieee", "vancouver"):
    lines = []
    for it in (it for it in items if it["style"] == style):
        x = it["x"]
        lines.append(" ".join(render(x, style, len(lines) + 1).split()))
        key.append({"file": style, "id": f"R{len(lines)}", "class": it["class"], "sub": it["sub"], "title": x["title"], "doi_printed": bool(x.get("print_doi") and x.get("doi")),
                    "true": it.get("true"), "source": x["url"], "raw": lines[-1]})
    (HERE / f"{style}.md").write_text("\n\n".join(lines) + "\n", encoding="utf-8")
(HERE / "answer_key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
