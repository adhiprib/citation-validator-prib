"""Usage: collect_series.py OUTPUT SEED. Conference papers from HAL that were printed in a proceedings series, with the name of the event.
For the comparison of event names with series names."""
import json
import random
import sys
import time
import urllib.parse
import urllib.request

rnd = random.Random(sys.argv[2])
# DOI prefixes: Journal of Physics: Conference Series, IOP Materials Science and Engineering, IOP Earth and Environmental Science, E3S, MATEC, EPJ and Procedia journals
SERIES = ["10.1088/1742-6596", "10.1088/1757-899X", "10.1088/1755-1315", "10.1051/e3sconf", "10.1051/matecconf", "10.1051/epjconf", "10.1016/j.egypro", "10.1016/j.proeng", "10.1016/j.procir"]
out = []
for s in SERIES:
    q = {"q": 'doiId_s:' + s.replace("/", r"\/").replace(":", r"\:") + "*", "fq": "docType_s:COMM", "wt": "json", "rows": 200,
         "fl": "title_s,authFullName_s,producedDateY_i,conferenceStartDateY_i,conferenceTitle_s,page_s,doiId_s,uri_s,volume_s,issue_s,journalTitle_s"}
    time.sleep(1)
    try:
        r = urllib.request.Request("https://api.archives-ouvertes.fr/search/?" + urllib.parse.urlencode(q), headers={"User-Agent": "citation-benchmark/1.0"})
        docs = json.load(urllib.request.urlopen(r, timeout=30))["response"]["docs"]
    except Exception as e:
        print("FAILED", s, repr(e), file=sys.stderr)
        continue
    rows = [{"src": "hal", "series": s, "title": x["title_s"][0], "authors": x["authFullName_s"], "year": str(x["producedDateY_i"]), "journal": x["conferenceTitle_s"], "volume": None,
             "issue": None, "pages": x.get("page_s") or "", "doi": x["doiId_s"], "url": x["uri_s"], "hal_volume": x.get("volume_s"), "hal_journal": x.get("journalTitle_s")}
            for x in docs if x.get("conferenceTitle_s") and x.get("authFullName_s") and x.get("title_s") and x.get("producedDateY_i") and len(x["authFullName_s"]) <= 8]
    print(s, len(docs), len(rows), sum(bool(x["pages"]) for x in rows), file=sys.stderr)
    out += rnd.sample(rows, min(4, len(rows)))
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
