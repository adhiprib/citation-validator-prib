"""Usage: collect_series.py OUTPUT SEED. For the comparison of names: conference papers from HAL that were printed in a proceedings series, with the
name of the event, and DOAJ articles whose journal name is in another script."""
import json
import random
import re
import sys
import time
import urllib.parse
import urllib.request

rnd = random.Random(sys.argv[2])
# DOI prefixes: Journal of Physics: Conference Series, IOP Materials Science and Engineering, IOP Earth and Environmental Science, E3S, MATEC, EPJ and Procedia journals
SERIES = ["10.1088/1742-6596", "10.1088/1757-899X", "10.1088/1755-1315", "10.1051/e3sconf", "10.1051/matecconf", "10.1051/epjconf", "10.1016/j.egypro", "10.1016/j.proeng", "10.1016/j.procir"]
out = []


def get(url):
    for wait in (5, 20, 60):
        try:
            time.sleep(1)
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "citation-benchmark/1.0"}), timeout=60))
        except Exception as e:
            print("retry", url[:100], repr(e), file=sys.stderr)
            time.sleep(wait)
    return None


for s in SERIES:
    q = {"q": 'doiId_s:' + s.replace("/", r"\/").replace(":", r"\:") + "*", "fq": "docType_s:COMM", "wt": "json", "rows": 200,
         "fl": "title_s,authFullName_s,producedDateY_i,conferenceStartDateY_i,conferenceTitle_s,page_s,doiId_s,uri_s,volume_s,issue_s,journalTitle_s"}
    r = get("https://api.archives-ouvertes.fr/search/?" + urllib.parse.urlencode(q))
    if not r:
        print("FAILED", s, file=sys.stderr)
        if not out:
            break  # the service is down
        continue
    docs = r["response"]["docs"]
    rows = [{"src": "hal", "series": s, "title": x["title_s"][0], "authors": x["authFullName_s"], "year": str(x["producedDateY_i"]), "journal": x["conferenceTitle_s"], "volume": None,
             "issue": None, "pages": x.get("page_s") or "", "doi": x["doiId_s"], "url": x["uri_s"], "hal_volume": x.get("volume_s"), "hal_journal": x.get("journalTitle_s")}
            for x in docs if x.get("conferenceTitle_s") and x.get("authFullName_s") and x.get("title_s") and x.get("producedDateY_i") and len(x["authFullName_s"]) <= 8]
    print(s, len(docs), len(rows), sum(bool(x["pages"]) for x in rows), file=sys.stderr)
    out += rnd.sample(rows, min(4, len(rows)))
script = []
for lang in ("RU", "UK", "FA", "AR", "ZH", "KO"):
    r = get("https://doaj.org/api/search/articles/" + urllib.parse.quote(f"bibjson.journal.language:{lang} AND bibjson.title:(analysis OR method OR effect)") + f"?pageSize=100&page={rnd.randint(1, 5)}")
    rows = []
    for x in (r or {}).get("results", []):
        b = x["bibjson"]
        j, doi = b.get("journal") or {}, next((i.get("id") for i in b.get("identifier") or [] if (i.get("type") or "").lower() == "doi"), None)
        if doi and j.get("title") and not re.search("[A-Za-z]", j["title"]) and re.search("[A-Za-z]{4}", b.get("title") or "") and b.get("author") and b.get("year") and j.get("volume"):
            rows.append({"src": "doaj", "language": lang, "title": b["title"].strip(), "authors": [a["name"] for a in b["author"] if a.get("name")], "year": b["year"], "journal": j["title"], "volume": j["volume"],
                         "issue": j.get("number"), "pages": "-".join(filter(None, (b.get("start_page"), b.get("end_page")))), "doi": doi, "url": "https://doaj.org/article/" + x["id"]})
    print(lang, len(rows), file=sys.stderr)
    script += rnd.sample(rows, min(3, len(rows)))
out = {"series": out, "script": script}
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
