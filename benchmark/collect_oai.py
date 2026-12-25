"""Draw Indonesian journal articles without a DOI from the journals' own OAI-PMH feeds, the interface that they offer for harvesting.

python benchmark/collect_oai.py OUTPUT SEED. The hosts are Indonesian universities; dates are drawn at random. No validator code.
"""
import json
import random
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

HOSTS = """ejournal.undip.ac.id jurnal.ugm.ac.id ejournal.unesa.ac.id journal.uny.ac.id jurnal.unej.ac.id ojs.unud.ac.id journal.unnes.ac.id
ejournal.upi.edu jurnal.untan.ac.id jurnal.usu.ac.id jurnal.usk.ac.id ejurnal.its.ac.id jurnal.uns.ac.id publikasi.mercubuana.ac.id jurnal.polban.ac.id
jurnal.pnj.ac.id journal.ipb.ac.id jurnal.unpad.ac.id ejournal.uin-suka.ac.id journal.uin-alauddin.ac.id ejournal.unsrat.ac.id jurnal.unissula.ac.id
journal.umy.ac.id journals.ums.ac.id ejournal.umm.ac.id journal.uii.ac.id jurnal.unmer.ac.id jurnal.unimed.ac.id ejournal.unib.ac.id jurnal.fkip.unila.ac.id
ejournal.undiksha.ac.id ojs.unm.ac.id journal.unhas.ac.id jurnal.untad.ac.id jurnal.umj.ac.id ejournal.gunadarma.ac.id journal.trunojoyo.ac.id
jurnal.polinema.ac.id ejournal.itn.ac.id ejournal.unp.ac.id jurnal.unsur.ac.id journal.unpak.ac.id ejurnal.unisri.ac.id jurnal.ustjogja.ac.id""".split()
INDONESIAN = re.compile(r"\b(dan|dengan|pada|terhadap|untuk|di|dalam|sebagai|menggunakan|pengaruh|analisis|yang|dari)\b", re.I)
NS = {"o": "http://www.openarchives.org/OAI/2.0/", "d": "http://purl.org/dc/elements/1.1/"}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "citation-benchmark/1.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return ET.fromstring(re.sub(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b"", r.read()))


def parse(rec, host):
    f = {k: [" ".join(e.text.split()) for e in rec.findall(f".//d:{k}", NS) if e.text] for k in ("title", "creator", "source", "identifier", "relation", "date", "type")}
    if not f["title"] or not f["creator"] or "10." in " ".join(f["identifier"] + f["relation"]) and re.search(r"\b10\.\d{4,}/", " ".join(f["identifier"] + f["relation"])):
        return None
    title = f["title"][0]
    src = next((re.match(r"(.+?)[;,.]\s*Vol\.?\s*(\d+)[,.;]?\s*(?:No\.?|Issue)\s*(\d+)\D*?\((\d{4})\).*?;\s*(\d+\s*-\s*\d+)\s*$", s) for s in f["source"] if re.search(r"Vol", s) and re.search(r"\d+\s*-\s*\d+\s*$", s)), None)
    url = next((i for i in f["identifier"] if i.startswith("http")), None)
    if not src or not url or len(title.split()) < 6 or len(INDONESIAN.findall(title)) < 2 or not all("," in c for c in f["creator"]):
        return None
    return {"host": host, "title": title, "authors": [c.split(";")[0] for c in f["creator"]], "journal": src[1], "volume": src[2], "issue": src[3],
            "year": src[4], "pages": re.sub(r"\s", "", src[5]), "source": url}


def host_records(host, seed):
    rnd, out, log = random.Random(f"{seed}{host}"), [], []
    base = next((b for b in (f"https://{host}/index.php/index/oai", f"https://{host}/index/oai") if ok(b, log)), None)
    for _ in range(6 if base else 0):
        y, m = rnd.randint(2012, 2024), rnd.randint(1, 12)
        q = urllib.parse.urlencode({"verb": "ListRecords", "metadataPrefix": "oai_dc", "from": f"{y}-{m:02}-01", "until": f"{y + (m > 9)}-{(m + 2) % 12 + 1:02}-01"})
        try:
            recs = get(base + "?" + q).findall(".//o:record", NS)
            good = [p for p in (parse(r, host) for r in recs) if p]
            log.append(f"{y}-{m:02}: {len(recs)}/{len(good)}")
            rnd.shuffle(good)
            out += good[:3]
        except Exception as e:
            log.append(f"{y}-{m:02}: {type(e).__name__} {str(e)[:40]}")
        time.sleep(1)
    print(host, base, log, flush=True)
    return out


def ok(url, log):
    try:
        return get(url + "?verb=Identify").find("o:Identify", NS) is not None
    except Exception as e:
        log.append(f"{type(e).__name__} {str(e)[:50]}")
        return False


if __name__ == "__main__":
    with ThreadPoolExecutor(12) as ex:
        found = [x for part in ex.map(lambda h: host_records(h, sys.argv[2]), HOSTS) for x in part]
    json.dump(found, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(found), "records from", len({x["host"] for x in found}), "hosts")
