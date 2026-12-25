"""Collect real works from catalogues that the validator does not search: PubMed, DOAJ, HAL (conference
papers), the German National Library and the arXiv listing. Writes a pool; build.py turns it into the test set. Seeded, no manual picking."""
import collections
import json
import random
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 20261225
LOCAL = threading.local()  # one generator per source, so that parallel sources stay reproducible
FAILS = collections.Counter()
TOPICS = ["heat transfer", "corrosion", "nuclear reactor", "solar energy", "machine learning", "concrete", "nursing education", "water quality",
          "biomass", "vibration", "supply chain", "cancer screening", "soil erosion", "antibiotic resistance", "welding", "wind turbine"]
ID_TOPICS = ["analisis", "pengaruh", "pembelajaran", "perancangan", "turbin", "reaktor", "kesehatan", "pertanian", "ekonomi", "mesin", "siswa", "limbah"]


def get(url, **q):
    url += ("?" + urllib.parse.urlencode(q)) if q else ""
    host = urllib.parse.urlparse(url).hostname
    if FAILS[host] >= 4:
        return None
    for i in range(2):
        try:
            time.sleep(1)
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "citation-benchmark/1.0"}), timeout=20) as r:
                text = r.read().decode("utf-8", "replace")
                FAILS[host] = 0
                return text
        except Exception as e:
            print("retry", url[:120], e, file=sys.stderr)
            FAILS[host] += 1
            time.sleep(3)
    return None


def pubmed(term, n):
    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
    r = get(base + "esearch.fcgi", db="pubmed", term=term, retmode="json", retmax=5000)
    if not r:
        return []
    ids = json.loads(r)["esearchresult"]["idlist"]
    ids = LOCAL.rnd.sample(ids, min(n, len(ids)))
    out = []
    for x in json.loads(get(base + "esummary.fcgi", db="pubmed", id=",".join(ids), retmode="json"))["result"].values():
        if not isinstance(x, dict) or not x.get("authors"):
            continue
        out.append({"src": "pubmed", "title": re.sub("<[^>]+>", "", x["title"]).rstrip("."), "authors": [a["name"] for a in x["authors"] if a.get("authtype") == "Author"],
                    "year": x["pubdate"][:4], "journal": x["fulljournalname"], "abbr": x["source"], "volume": x["volume"], "issue": x["issue"], "pages": x["pages"],
                    "doi": next((i["value"] for i in x["articleids"] if i["idtype"] == "doi"), None), "types": x["pubtype"],
                    "url": f"https://pubmed.ncbi.nlm.nih.gov/{x['uid']}/"})
    return out


def doaj(query, n):
    r = get("https://doaj.org/api/search/articles/" + urllib.parse.quote(query), page=LOCAL.rnd.randint(1, 5), pageSize=60)
    if not r:
        return []
    rows = json.loads(r).get("results", [])
    out = []
    for x in LOCAL.rnd.sample(rows, min(n, len(rows))):
        b = x["bibjson"]
        j = b.get("journal") or {}
        out.append({"src": "doaj", "title": re.sub("<[^>]+>", "", b.get("title") or "").strip(), "authors": [a["name"] for a in b.get("author") or [] if a.get("name")], "year": b.get("year"),
                    "journal": j.get("title"), "country": j.get("country"), "language": j.get("language"), "volume": j.get("volume"), "issue": j.get("number"),
                    "pages": "-".join(filter(None, (b.get("start_page"), b.get("end_page")))),
                    "doi": next((i.get("id") for i in b.get("identifier") or [] if (i.get("type") or "").lower() == "doi"), None),
                    "url": "https://doaj.org/article/" + x["id"]})
    return out


def hal(q, n):
    r = get("https://api.archives-ouvertes.fr/search/", q=f'title_t:"{q}"', fq="docType_s:COMM AND language_s:en AND producedDateY_i:[2008 TO 2023]", wt="json", rows=100,
            fl="title_s,authFullName_s,producedDateY_i,conferenceStartDateY_i,conferenceTitle_s,page_s,doiId_s,uri_s,proceedings_s")
    if not r:
        return []
    out = [{"src": "hal", "title": x["title_s"][0], "authors": x["authFullName_s"], "year": str(x.get("conferenceStartDateY_i") or x["producedDateY_i"]), "journal": x["conferenceTitle_s"],
            "volume": None, "issue": None, "pages": x.get("page_s") or "", "doi": x.get("doiId_s"), "url": x["uri_s"]}
           for x in json.loads(r)["response"]["docs"] if x.get("conferenceTitle_s") and x.get("authFullName_s")]
    return LOCAL.rnd.sample(out, min(n, len(out)))


def dnb(topic, n):
    r = get("https://services.dnb.de/sru/dnb", version="1.1", operation="searchRetrieve", recordSchema="MARC21-xml", maximumRecords=100,
            query=f'{topic} and spr=eng and jhr<2024')
    if not r:
        return []
    ns, out = {"m": "http://www.loc.gov/MARC21/slim"}, []
    for rec in ET.fromstring(r).iter("{http://www.loc.gov/MARC21/slim}record"):
        def f(tag, codes):
            for d in rec.findall(f"m:datafield[@tag='{tag}']", ns):
                v = [re.sub("[\x98\x9c]", "", s.text) for c in codes for s in d.findall(f"m:subfield[@code='{c}']", ns) if s.text]
                if v:
                    return v
            return []
        yr = re.search(r"(19|20)\d\d", " ".join(f("264", "c") + f("260", "c")))
        author, title, pub = f("100", "a"), f("245", "a"), f("264", "b") + f("260", "b")
        if rec.find("m:datafield[@tag='502']", ns) is not None:  # a thesis, not a book
            continue
        if author and title and yr and pub and int(yr[0]) >= 1980:
            others = [s.text for d in rec.findall("m:datafield[@tag='700']", ns) for s in d.findall("m:subfield[@code='a']", ns)]
            out.append({"src": "dnb", "title": title[0].strip(" /:"), "subtitle": (f("245", "b") or [""])[0].strip(" /:"), "authors": author + others, "resp": f("245", "c"),
                        "year": yr[0], "publisher": pub[0].strip(" ,:"), "edition": (f("250", "a") or [""])[0], "isbn": (f("020", "a") or [None])[0],
                        "url": "https://d-nb.info/" + rec.find("m:controlfield[@tag='001']", ns).text})
    return LOCAL.rnd.sample(out, min(n, len(out)))


def arxiv(q, n):
    r = get("https://export.arxiv.org/api/query", search_query=f'all:"{q}"', start=LOCAL.rnd.randint(0, 100), max_results=30)
    if not r:
        return []
    a = {"a": "http://www.w3.org/2005/Atom"}
    out = [{"src": "arxiv", "title": " ".join(e.findtext("a:title", "", a).split()), "authors": [x.findtext("a:name", "", a) for x in e.findall("a:author", a)],
            "year": e.findtext("a:published", "", a)[:4], "arxiv": re.sub(r"v\d+$", "", e.findtext("a:id", "", a).split("/abs/")[-1]), "url": e.findtext("a:id", "", a)}
           for e in ET.fromstring(r).findall("a:entry", a)]
    return LOCAL.rnd.sample(out, min(n, len(out)))


JOBS = {"pubmed": [(pubmed, f'"{t}"[tiab] AND 2008:2023[dp] AND journal article[pt] AND english[la] NOT retracted publication[pt]', 5) for t in TOPICS],
        "retracted": [(pubmed, '"retracted publication"[pt] AND 2006:2022[dp] AND english[la]', 30)],
        "doaj": [(doaj, f'bibjson.title:"{t}" AND NOT bibjson.journal.country:ID', 5) for t in TOPICS],
        "doaj_id": [(doaj, f"bibjson.title:{t} AND bibjson.journal.country:ID", 8) for t in ID_TOPICS],
        "hal": [(hal, t, 3) for t in TOPICS], "books": [(dnb, f'tit="{t}" and vlg={p}', 3) for t in ("heat transfer", "corrosion", "nuclear", "solar", "thermodynamics", "nursing", "hydrology", "vibration") for p in ("Wiley", "Springer")], "arxiv": [(arxiv, t, 3) for t in TOPICS[:8]]}


def run(key):
    LOCAL.rnd = random.Random(f"{SEED}-{key}")
    out, t0 = [], time.time()
    for fn, arg, n in JOBS[key]:
        try:
            out += fn(arg, n)
        except Exception as e:
            print("FAILED", key, arg, repr(e), file=sys.stderr)
    print(key, len(out), "records", round(time.time() - t0), "s", file=sys.stderr)
    return key, out


with ThreadPoolExecutor(len(JOBS)) as ex:
    pool = dict(ex.map(run, JOBS))


def near_journal(x):
    """The most similar name of another real journal: a hard case for the journal comparison."""
    words = lambda t: {w for w in re.findall(r"\w+", t.lower()) if w not in {"of", "the", "and", "in", "for", "journal", "international", "jurnal"}}
    own = words(re.sub(r"\(.*?\)|[:=].*", "", x["journal"]))
    keys = sorted(own, key=len)[-2:]
    r = get("https://doaj.org/api/search/journals/" + urllib.parse.quote(" AND ".join(f"bibjson.title:{w}" for w in keys)), pageSize=50) if keys else None
    names = {j["bibjson"]["title"] for j in json.loads(r)["results"]} if r else set()
    names = [n for n in names if words(n) != own and keys and words(n) & own]
    return max(sorted(names), key=lambda n: len(words(n) & own) / len(words(n) | own), default=None)


for x in [x for k in ("pubmed", "doaj") for x in pool[k] if x["journal"] and x["doi"] and x["volume"] and re.fullmatch(r"\d+-\d+", x["pages"] or "")][:45]:
    x["near"] = near_journal(x)
print("near names", sum(bool(x.get("near")) for k in ("pubmed", "doaj") for x in pool[k]), file=sys.stderr)
json.dump(pool, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
