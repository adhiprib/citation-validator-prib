"""Deterministic tests of existence, metadata and integrity checks (mock network)."""
import json
import socket

import pytest
from conftest import FIX, ROOT, Web, cr
from cvp.net import AccessError, Client

GOOD = "Smith, A., & Jones, A. (2020). Heat transfer in packed beds. Journal of Heat Transfer, 12(3), 1–9. https://doi.org/10.1000/x"
NODOI = GOOD.split(" https")[0]


def test_correct_doi_is_verified_with_evidence(run):
    r = run(GOOD, Web([cr()]))
    assert r["status"] == "VERIFIED" and r["evidence"][0]["url"].startswith("https://") and r["evidence"][0]["accessed"]


def test_real_doi_with_wrong_title_is_not_verified(run):
    r = run(GOOD.replace("Heat transfer in packed beds", "Quantum gravity for beginners"), Web([cr()]))
    assert r["status"] == "METADATA_MISMATCH"
    assert "IDENTIFIER_POINTS_TO_OTHER_WORK" in [f["code"] for f in r["findings"]]


def test_unregistered_doi_and_unknown_title(run):
    r = run(GOOD)
    assert r["status"] == "NOT_FOUND" and r["findings"][0]["code"] == "DOI_NOT_REGISTERED"
    assert "fabricated" in r["reason"]


def test_wrong_doi_but_real_work_proposes_recorded_doi(run):
    r = run(GOOD.replace("10.1000/x", "10.1000/typo"), Web(search=[cr()]))
    assert r["status"] == "METADATA_MISMATCH" and r["record"]["doi"] == "10.1000/x"


def test_no_doi_exact_match(run):
    r = run(NODOI, Web(search=[cr()]))
    assert r["status"] == "VERIFIED" and any(f["code"] == "DOI_AVAILABLE" for f in r["findings"])


def test_similar_title_is_only_a_candidate(run):
    r = run(NODOI, Web(search=[cr(title="Heat transfer in packed beds of spheres", authors=("Brown",))]))
    assert r["status"] in ("NOT_FOUND", "AMBIGUOUS") and r["record"] is None
    r = run(NODOI, Web(search=[cr(title="Heat transfer in packed bed")]))
    assert r["status"] == "AMBIGUOUS" and r["candidates"]


def test_same_title_other_people_is_not_verified(run):
    assert run(NODOI, Web(search=[cr(authors=("Tanaka", "Sato"))]))["status"] != "VERIFIED"


def test_two_equal_records_are_ambiguous(run):
    assert run("Smith, A. (2020). Heat transfer in packed beds.", Web(search=[cr(authors=("Smith",)), cr("10.1000/y", authors=("Smith",), journal="Other")]))["status"] == "AMBIGUOUS"


@pytest.mark.parametrize("change,field", [(("2020", "2017"), "year"), (("12(3)", "13(3)"), "volume"), (("12(3)", "12(4)"), "issue"),
                                          (("1–9", "21–29"), "pages"), (("Journal of Heat Transfer", "Nuclear Engineering and Design"), "container"),
                                          (("Smith, A., & Jones, A.", "Jones, A., & Smith, A."), "authors")])
def test_each_wrong_field_is_named(run, change, field):
    r = run(GOOD.replace(*change), Web([cr()]))
    assert r["status"] == "METADATA_MISMATCH" and field in [m["field"] for m in r["mismatches"]]


def test_abbreviated_journal_short_pages_and_accents(run):
    raw = "1. Muller A, Jones A. Heat transfer in packed beds. J Heat Transf. 2020;12(3):637-41."
    assert run(raw, Web(search=[cr(authors=("Müller", "Jones"), page="637-641")]))["status"] == "VERIFIED"


def test_transliteration_mueller(run):
    assert run(GOOD.replace("Smith", "Mueller"), Web([cr(authors=("Müller", "Jones"))]))["status"] == "VERIFIED"


def test_online_first_year_is_minor(run):
    r = run(GOOD.replace("2020", "2021"), Web([cr()]))
    assert [m["result"] for m in r["mismatches"]] == ["minor"]
    assert run(GOOD.replace("2020", "2021"), Web([cr(**{"published-print": {"date-parts": [[2021]]}})]))["status"] == "VERIFIED"


def test_subtitle_may_be_left_out(run):
    assert run(GOOD, Web([cr(title="Heat transfer in packed beds: a review")]))["status"] == "VERIFIED"


@pytest.mark.parametrize("sep", [": ", " — ", " – ", " - "])
def test_extra_subtitle_requires_review(run, sep):
    from cvp.report import proposals

    raw = GOOD.replace("beds.", f"beds{sep}Trials on 320 pumps.")
    r = run(raw, Web([cr()]), parse_notes=["author/title boundary guessed"])
    assert r["status"] == "METADATA_MISMATCH"
    assert [f["code"] for f in r["findings"]] == ["UNCONFIRMED_SUBTITLE"]
    assert [m["field"] for m in r["mismatches"]] == ["title"]
    assert "320 pumps" in r["mismatches"][0]["cited"]
    assert not proposals([r])


def test_extra_subtitle_preserves_doi_notice(run):
    work = cr(**{"updated-by": [{"type": "retraction", "DOI": "10.1000/notice"}]})
    r = run(GOOD.replace("beds.", "beds: Trials on 320 pumps."), Web([work]))
    assert r["status"] == "METADATA_MISMATCH"
    assert r["integrity"]["status"] == "RETRACTED"


@pytest.mark.parametrize("change,field", [(("2020", "2021"), "year"), (("Smith, A.", "Smith, B."), "authors"), (("Smith, A., & Jones, A.", "Smith, A."), "authors")])
def test_second_small_error_does_not_hide_a_retraction(run, change, field):
    work = cr(**{"updated-by": [{"type": "retraction", "DOI": "10.1000/notice"}]})
    r = run(GOOD.replace("beds.", "beds: Trials on 320 pumps.").replace(*change), Web([work]))
    assert r["status"] == "METADATA_MISMATCH" and [m["field"] for m in r["mismatches"]] == ["title", field]
    assert r["integrity"]["status"] == "RETRACTED"


def test_extra_subtitle_with_pmid_only_keeps_the_notice(run, monkeypatch):
    from cvp import sources
    work = sources._crossref_record(cr(**{"updated-by": [{"type": "retraction", "DOI": "10.1000/notice"}]}), {"url": "https://pubmed.ncbi.nlm.nih.gov/1/", "accessed": "2026-12-25"})
    monkeypatch.setattr(sources, "pubmed_id", lambda c, pmid: {**work, "source": "pubmed"})
    r = run(NODOI.replace("beds.", "beds: Trials on 320 pumps."), pmid="1")
    assert r["status"] == "METADATA_MISMATCH" and r["integrity"]["status"] == "RETRACTED"


def test_extra_subtitle_by_other_people_is_not_the_cited_work(run):
    r = run(GOOD.replace("beds.", "beds: Trials on 320 pumps."), Web([cr(authors=("Tanaka", "Sato"))]))
    assert r["status"] == "METADATA_MISMATCH" and r["integrity"]["status"] == "UNKNOWN"


def test_separately_recorded_subtitle_is_valid(run):
    raw = GOOD.replace("beds.", "beds: Trials on 320 pumps.")
    r = run(raw, Web([cr(subtitle=["Trials on 320 pumps"])]))
    assert r["status"] == "VERIFIED" and not r["findings"]


def test_extra_subtitle_without_identifier_is_only_a_lead(run):
    raw = NODOI.replace("beds.", "beds: Trials on 320 pumps.")
    r = run(raw, Web(search=[cr()]))
    assert r["status"] == "AMBIGUOUS" and r["candidates"]


def test_preprint_and_journal_version_stay_apart(run):
    pre = cr("10.48550/p", type="posted-content", year=2019, journal="bioRxiv", volume=None, issue=None, page=None)
    r = run(NODOI, Web(search=[pre, cr()]))
    assert r["status"] == "VERIFIED" and r["record"]["doi"] == "10.1000/x"
    assert any(f["code"] == "OTHER_VERSION_EXISTS" for f in r["findings"])


def test_doi_of_preprint_cited_as_article(run):
    r = run(GOOD, Web([cr(type="posted-content", journal=None, volume=None, issue=None, page=None)]))
    assert r["status"] == "METADATA_MISMATCH" and [m["field"] for m in r["mismatches"]] == ["type"]


def test_thesis_regulation_and_indonesian_article_are_unverifiable_not_false(run):
    for raw in ("Hartono, B. (2019). Analisis sistem pendingin reaktor. Skripsi, Universitas Contoh.",
                "Republik Indonesia. (1997). Undang-Undang Nomor 10 Tahun 1997 tentang Ketenaganukliran.",
                "Hartono, B. (2019). Pengaruh suhu terhadap laju korosi pada pipa. Jurnal Teknik Contoh, 2(1), 5–9."):
        assert run(raw)["status"] == "UNVERIFIABLE", raw


def test_manual_record_from_garuda_counts_as_evidence(run):
    raw = "Hartono, B. (2019). Pengaruh suhu terhadap laju korosi pada pipa. Jurnal Teknik Contoh, 2(1), 5–9."
    man = dict(source="garuda", evidence_url="https://garuda.example/1", accessed="2026-12-25", title="Pengaruh Suhu terhadap Laju Korosi pada Pipa",
               authors=[{"family": "Hartono", "given": "Budi"}], years=[2019])
    r = run(raw, manual=[man])
    assert r["status"] == "VERIFIED" and r["evidence"][0]["family"] == "manual" and r["integrity"]["status"] == "UNKNOWN"


# -- integrity
@pytest.mark.parametrize("kinds,want", [(["retraction"], "RETRACTED"), (["expression_of_concern"], "EXPRESSION_OF_CONCERN"), (["corrigendum"], "CORRECTED"),
                                        (["correction", "retraction"], "RETRACTED"), (["partial_retraction"], "CORRECTED"), ([], "NO_NOTICE_FOUND"), (["new_version"], "NO_NOTICE_FOUND")])
def test_notices(run, kinds, want):
    r = run(GOOD, Web([cr(**{"updated-by": [{"type": k, "DOI": "10.1000/n", "source": "publisher"} for k in kinds]})]))
    assert r["status"] == "VERIFIED" and r["integrity"]["status"] == want
    if want == "NO_NOTICE_FOUND":
        assert "does not prove" in r["integrity"]["note"]


def test_retracted_title_prefix(run):
    assert run(GOOD, Web([cr(title="RETRACTED: Heat transfer in packed beds")]))["integrity"]["status"] == "RETRACTED"


# -- network failures
@pytest.mark.parametrize("bad", [socket.timeout("timed out"), 429, 503])
def test_failures_are_access_errors(run, bad):
    hosts = ("api.crossref.org", "doi.org", "api.openalex.org", "www.ebi.ac.uk", "api.semanticscholar.org")
    r = run(GOOD, Web(fail=dict.fromkeys(hosts, bad)))
    assert r["status"] == "ACCESS_ERROR" and r["integrity"]["status"] == "UNKNOWN"


def test_crossref_down_never_gives_not_found(run):
    assert run(NODOI, Web(fail={"api.crossref.org": 503}))["status"] == "ACCESS_ERROR"


def test_retry_is_bounded_then_host_is_left_alone():
    w, naps = Web(fail={"api.crossref.org": 429}), []
    c = Client(transport=w, sleep=naps.append, retries=2)
    for _ in range(6):
        with pytest.raises(AccessError):
            c.get("https://api.crossref.org/works/10.1/x")
    assert len(w.calls) == 9 and max(naps) <= 30  # three requests of three attempts, then silence


def test_retry_recovers():
    n = []

    def flaky(url, h, t):
        n.append(1)
        return (429, {}, b"") if len(n) == 1 else (200, {}, b"{}")
    assert Client(transport=flaky, sleep=lambda s: None).get("https://doi.org/ra/x")["status"] == 200


def test_cache_allowlist_and_no_secret_in_evidence(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "SECRET123")
    from cvp.sources import openalex_search
    w = Web()
    c = Client(tmp_path, transport=w, sleep=lambda s: None)
    openalex_search(c, {"title": "abc"})
    openalex_search(c, {"title": "abc"})
    assert len(w.calls) == 1 and "SECRET123" in w.calls[0][0]
    assert "SECRET123" not in "".join(p.read_text() for p in tmp_path.iterdir())
    with pytest.raises(AccessError):
        c.get("https://evil.example/works")
    with pytest.raises(AccessError):
        c.get("http://api.crossref.org/works")


# -- recorded public data
def test_recorded_demo(tmp_path):
    import cv
    cv.main(["audit", str(ROOT / "examples/demo_references.md"), "--offline", "--responses", str(FIX / "recorded_responses.json"), "--out", str(tmp_path)])
    a = json.loads((tmp_path / "audit.json").read_text())
    got = {r["id"]: (r["status"], r["integrity"]["status"]) for r in a["results"]}
    assert got == {"R1": ("VERIFIED", "NO_NOTICE_FOUND"), "R2": ("VERIFIED", "NO_NOTICE_FOUND"), "R3": ("METADATA_MISMATCH", "UNKNOWN"),
                   "R4": ("NOT_FOUND", "UNKNOWN"), "R5": ("VERIFIED", "RETRACTED"), "R6": ("VERIFIED", "RETRACTED"), "R7": ("VERIFIED", "UNKNOWN"),
                   "R8": ("ACCESS_ERROR", "UNKNOWN"), "R9": ("UNVERIFIABLE", "UNKNOWN"), "R10": ("METADATA_MISMATCH", "NO_NOTICE_FOUND"),
                   "R11": ("VERIFIED", "CORRECTED")}
    for r in a["results"]:
        assert r["status"] != "VERIFIED" or r["evidence"]
    assert all((tmp_path / f).exists() for f in ("report.md", "audit.csv", "pending_urls.json"))
