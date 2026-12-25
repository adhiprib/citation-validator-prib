"""Records from the SciSpace connector. The script itself never contacts SciSpace."""
import json

import pytest
from conftest import FIX, Web, cr
from cvp.extract import parse_reference
from cvp.net import Client
from cvp.sources import scispace_record
from cvp.verify import verify

ITEMS = {i["ref_id"]: i for i in json.loads((FIX / "scispace.json").read_text(encoding="utf-8"))}
KHAKIM = ("Khakim, A. (2015). Analisis keselamatan termohidrolik bulk shielding reaktor Kartini. "
          "Jurnal Teknologi Reaktor Nuklir Tri Dasa Mega, 17(3), 115–126.")
DIBYO = ("Dibyo, S., Hastuti, E. P., & Irianto, I. D. (2015). Analisis desain proses sistem pendingin pada reaktor riset inovatif 50 MW. "
         "Jurnal Teknologi Reaktor Nuklir Tri Dasa Mega, 17(1), 19–30.")


def check(raw, key, web=None):
    web = web or Web()
    ref = {"id": "R1", "label": None, "raw": raw, **parse_reference(raw)}
    return verify(ref, Client(transport=web, sleep=lambda s: None), leads=[scispace_record(ITEMS[key])] if key else ()), web


def test_record_shape():
    r = scispace_record(ITEMS["R1"])
    assert [a["family"] for a in r["authors"]] == ["LeCun", "Bengio", "Hinton"]  # the reply repeats two of them
    assert r["evidence_url"] == "https://scispace.com/papers/deep-learning-1yhycv11u1" and r["doi"] == "10.1038/nature14539"


@pytest.mark.parametrize("raw,key", [(KHAKIM, "R2"), (DIBYO, "R10")])
def test_indonesian_article_found_only_there(raw, key):
    assert check(raw, None)[0]["status"] == "UNVERIFIABLE"
    r, web = check(raw, key)
    assert r["status"] == "VERIFIED" and r["evidence"][0]["source"] == "scispace"
    assert r["confidence"] == "medium" and r["integrity"]["status"] == "UNKNOWN"  # no notices there
    assert not any("scispace" in url for url, _ in web.calls)


@pytest.mark.parametrize("raw,key", [(KHAKIM, "R2"), (DIBYO, "R10")])
def test_scispace_cannot_confirm_extra_subtitle(raw, key):
    altered = raw.replace(". Jurnal", ": Uji pada 320 pompa. Jurnal")
    r, _ = check(altered, key)
    assert r["status"] == "AMBIGUOUS" and r["candidates"][0]["source"] == "scispace"
    assert r["integrity"]["status"] == "UNKNOWN"


def test_its_doi_is_read_at_crossref():
    w = cr("10.17146/tdm.2015.17.3.2321", "Analisis keselamatan termohidrolik bulk shielding reaktor Kartini", ("Khakim",), 2015,
           "Jurnal Teknologi Reaktor Nuklir Tri Dasa Mega", "17", "3", "999-1000")
    r, _ = check(KHAKIM, "R2", Web([w]))
    assert r["record"]["source"] == "crossref" and [m["field"] for m in r["mismatches"]] == ["pages"]
    assert r["integrity"]["status"] == "NO_NOTICE_FOUND" and r["independent_families"] == ["crossref"]


def test_same_topic_is_not_a_match_and_not_a_wrong_identifier():
    r, _ = check("Pranowo, B. (2020). Quantum neutron lattices for reactor vessels. Journal of Imaginary Studies, 4(2), 11–29.", "R2")
    assert r["status"] == "NOT_FOUND" and not r["findings"]


def test_cli(tmp_path, capsys):
    import cv
    src, out = tmp_path / "m.md", tmp_path / "out"
    src.write_text("## Daftar Pustaka\n\n" + KHAKIM + "\n", encoding="utf-8")
    f = tmp_path / "s.json"
    f.write_text(json.dumps([{**ITEMS["R2"], "ref_id": "R1"}]), encoding="utf-8")
    cv.main(["audit", str(src), "--offline", "--scispace", str(f), "--out", str(out)])
    assert json.loads((out / "audit.json").read_text(encoding="utf-8"))["results"][0]["status"] == "VERIFIED"
    f.write_text(json.dumps([{"ref_id": "R1", "paper": {"title": "x", "url": "https://example.org/"}}]), encoding="utf-8")
    with pytest.raises(SystemExit):
        cv.main(["audit", str(src), "--offline", "--scispace", str(f), "--out", str(out)])
