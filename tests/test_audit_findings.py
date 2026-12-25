"""Regressions from an outside review of v1.0.0: skipped sources, raw text in queries, claims without source identity."""
import json
import urllib.parse

import pytest
from conftest import ROOT, Web
from cvp import claims
from cvp.extract import parse_reference
from cvp.net import Client
from cvp.verify import DEFAULT_SOURCES, verify

NOTE = "Catatan lampiran yang tidak memiliki judul terpisah"
RAW = "Smith, A. (2020). An invented study of packed beds. Journal of Heat Transfer, 12(3), 1–9."


def check(raw, web, use=DEFAULT_SOURCES):
    ref = {"id": "R1", "label": None, "raw": raw, **parse_reference(raw)}
    return verify(ref, Client(transport=web, sleep=lambda s: None), use)


def test_entry_without_title_is_not_searched():
    web = Web()
    r = check(NOTE, web)
    assert r["status"] == "UNVERIFIABLE" and web.calls == [] and r["search_log"] == []


def test_raw_text_never_leaves():
    web = Web()
    long_author = "Catatan rahasia tentang peserta penelitian yang belum boleh dibuka kepada siapa pun"
    ref = {"id": "R1", "label": None, "raw": "RAHASIA " + RAW, **parse_reference(RAW), "authors": [{"family": long_author, "given": ""}]}
    verify(ref, Client(transport=web, sleep=lambda s: None))
    sent = " ".join(urllib.parse.unquote_plus(u) for u, _ in web.calls)
    assert web.calls and "RAHASIA" not in sent and "rahasia" not in sent


@pytest.mark.parametrize("use,fail,want", [
    (DEFAULT_SOURCES, {}, "NOT_FOUND"), (("crossref", "openalex"), {}, "NOT_FOUND"), (("crossref",), {}, "UNVERIFIABLE"),
    (("openalex", "semanticscholar"), {}, "UNVERIFIABLE"), (("crossref", "openalex"), {"api.openalex.org": 500}, "ACCESS_ERROR"),
    (("crossref",), {"api.crossref.org": 500}, "ACCESS_ERROR")])
def test_only_real_answers_count(use, fail, want):
    assert check(RAW, Web(fail=fail), use)["status"] == want


# -- claims
QUOTE = "The heat flux rose by 12 percent."
DOI = "10.1000/x"


def gate(tmp_path, url, text=QUOTE, status="VERIFIED", record=True, **ref):
    (tmp_path / "s.txt").write_text(text, encoding="utf-8")
    rec = {"doi": DOI, "title": "Heat transfer in packed beds", "authors": [{"family": "Smith", "given": "A."}]} if record else None
    res = [{"id": "R1", "status": status, "integrity": {"status": "UNKNOWN"}, "record": rec, "evidence": [],
            "cited": {"title": "Heat transfer in packed beds", "first_author": "Smith", "doi": DOI}, **ref}]
    return claims.gate({"claim": "c", "ref_id": "R1", "proposed_status": "SUPPORTED",
                        "evidence": {"access": "fulltext", "url": url, "accessed": "2026-12-25", "quote": QUOTE, "source_file": "s.txt"}}, res, tmp_path)


TOP = "Heat Transfer in Packed Beds\nA. Smith and B. Jones\n\n" + QUOTE


@pytest.mark.parametrize("url,text,status,identity", [
    ("https://doi.org/10.1000/x", QUOTE, "SUPPORTED", "IDENTIFIER"),
    ("https://publisher.example/doi/10.1000%2Fx/full", QUOTE, "SUPPORTED", "IDENTIFIER"),
    ("https://repo.example/123", TOP, "SUPPORTED", "TITLE_AND_AUTHOR"),
    ("https://doi.org/10.48550/arxiv.2001.00001", TOP, "SUPPORTED", "TITLE_AND_AUTHOR"),
    ("https://repo.example/123", QUOTE, "INSUFFICIENT_EVIDENCE", "UNCONFIRMED"),
    ("https://doi.org/10.1000/xy", QUOTE, "INSUFFICIENT_EVIDENCE", "CONFLICT"),
    ("https://repo.example/123", QUOTE + " word" * 1000 + " References. " + TOP, "INSUFFICIENT_EVIDENCE", "UNCONFIRMED")])
def test_source_identity(tmp_path, url, text, status, identity):
    r = gate(tmp_path, url, text)
    assert (r["status"], r["checks"]["source_identity"], r["checks"]["passage"]) == (status, identity, "FOUND")


def test_confidence_follows_the_reference(tmp_path):
    assert gate(tmp_path, "https://doi.org/10.1000/x")["confidence"] == "high"
    for status in ("METADATA_MISMATCH", "UNVERIFIABLE"):
        r = gate(tmp_path, "https://repo.example/1", TOP, status, record=status == "METADATA_MISMATCH")
        assert r["status"] == "SUPPORTED" and r["confidence"] == "medium" and status in " ".join(r["gate_notes"])
    # The printed DOI belongs to another work, so reading that DOI proves nothing about the cited one.
    assert gate(tmp_path, "https://doi.org/10.1000/x", status="METADATA_MISMATCH", record=False)["status"] == "INSUFFICIENT_EVIDENCE"


def test_output_folder_is_created(tmp_path):
    import cv
    out = tmp_path / "work" / "refs.json"
    cv.main(["extract", str(ROOT / "tests/fixtures/manuscript_ieee.md"), "--out", str(out)])
    assert len(json.loads(out.read_text(encoding="utf-8"))["refs"]) == 3
