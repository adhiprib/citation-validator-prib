"""False alarms that were left after the second accuracy test. The entries are made up."""
import json

import pytest
from conftest import Web, cr
from cvp.common import number_match, title_relation
from cvp.extract import parse_reference
from cvp.verify import compare

T = "Heat transfer in packed beds with coated copper spheres"
JPCS = "Journal of Physics: Conference Series"
NOTICE = [{"type": "retraction", "DOI": "10.1000/r", "updated": {"date-parts": [[2022, 1, 1]]}, "source": "publisher"}]


def codes(r):
    return [f["code"] for f in r["findings"]]


def test_bracketed_notice_is_not_part_of_the_title(run):
    assert title_relation(T, f"[Retracted] {T}") == "exact"
    r = run(f"Smith A, Jones A. {T}. Journal of Heat Transfer. 2020;12(3):1-9. doi: 10.1000/x", Web([cr(title=f"[Retracted] {T}")]))
    assert r["status"] == "VERIFIED" and r["integrity"]["status"] == "RETRACTED"


@pytest.mark.parametrize("a,b,same", [("7", "7-8", True), ("8", "7–8", True), ("7/8", "7", True), ("9", "7-8", False), ("7", "7-12", False), ("12", "13", False)])
def test_double_numbers(a, b, same):
    assert number_match(a, b) is same


def test_lower_case_family_name_is_an_author(run):
    raw = f"Smith A, Jones A, budiharja IK. {T}. Journal of Heat Transfer. 2020;12(3):1-9. doi: 10.1000/x"
    p = parse_reference(raw)
    assert [a["family"] for a in p["authors"]] == ["Smith", "Jones", "budiharja"] and p["title"] == T
    assert run(raw, Web([cr(title=T, authors=("Smith", "Jones", "Budiharja"))]))["status"] in ("VERIFIED", "METADATA_MISMATCH")
    assert not codes(run(raw, Web([cr(title=T, authors=("Smith", "Jones", "Budiharja"))])))


def test_misread_title_does_not_accuse_the_doi(run):
    # The parser may still take a name for the title. The recorded title is printed in the entry, so the DOI is right.
    raw = f"Smith A, Jones A, budiharja. {T}. Journal of Heat Transfer. 2020;12(3):1-9. doi: 10.1000/x"
    assert "IDENTIFIER_POINTS_TO_OTHER_WORK" not in codes(run(raw, Web([cr(title=T)]), title="budiharja"))
    other = raw.replace(T, "Convolutional networks for the monitoring of pumps")
    assert "IDENTIFIER_POINTS_TO_OTHER_WORK" in codes(run(other, Web([cr(title=T)]), title="budiharja"))


def test_single_names_and_affiliation_registered_as_author(run):
    raw = f"Sutarna and Wijaya, “{T},” Journal of Heat Transfer, vol. 12, no. 3, pp. 1–9, 2020, doi: 10.1000/x."
    assert [a["family"] for a in parse_reference(raw)["authors"]] == ["Sutarna", "Wijaya"]
    people = [{"name": "Universitas Contoh"}, {"family": "Sutarna"}, {"family": "Wijaya"}, {"name": "Universitas Contoh"}]
    assert run(raw, Web([cr(title=T, author=people)]))["status"] == "VERIFIED"
    assert run(raw.replace("Sutarna", "Hartono"), Web([cr(title=T, author=people)]))["status"] == "METADATA_MISMATCH"


def test_publisher_is_not_a_journal():
    p = parse_reference(f"Smith A. {T}. Springer International Publishing; 2018.")
    assert (p["kind"], p["publisher"], p["container"]) == ("book", "Springer International Publishing", None)
    assert parse_reference(f"Smith A. {T}. Journal of Printing and Publishing. 2018;4(1):1-9.")["kind"] == "article"


def event(raw, **kw):
    ref = {"raw": raw, **parse_reference(raw)}
    from cvp.sources import _crossref_record
    rec = _crossref_record(cr(title=T, **{"journal": JPCS, "volume": "2505", "issue": "1", "page": "012039", **kw}), {"url": "u", "accessed": "t"})
    return next(c for c in compare(ref, rec) if c["field"] == "container")["result"]


def test_conference_name_against_the_series_that_printed_it():
    ieee = f"A. Smith and A. Jones, “{T},” in *Flow 2020*, p. 012039, 2020."
    assert event(ieee) == "n/a"
    assert event(f"Smith A, Jones A. {T}. In: Nordic conference No. 5 : flow in porous media; 2020. p. art. 012039 (10 p.).") == "n/a"
    assert event(ieee.replace("012039", "012040")) == "major"  # nothing else confirms it
    assert event(ieee.replace("in *Flow 2020*", "*Applied Flow Letters*")) == "major"  # a journal, not an event
    assert event(ieee.replace("Flow 2020", "E3S Web of Conferences")) == "major"  # another series
    assert event(ieee, journal="Applied Energy") == "major"


class Library(Web):
    def __call__(self, url, headers, timeout):
        if "/api/books" in url:
            book = {"title": "Handbook of pumps and valves", "authors": [{"name": "Ann Smith"}], "publish_date": "2009",
                    "table_of_contents": [{"title": "v. 1. Pumps"}, {"title": "v. 2. Check valves"}]}
            return 200, {}, json.dumps({"ISBN:9780000000002": book}).encode()
        return super().__call__(url, headers, timeout)


@pytest.mark.parametrize("volume,author,code", [("Volume 2: Check valves", "Smith A", "RECORD_IS_A_SET"),
                                                ("Volume 2: Bird songs", "Smith A", "IDENTIFIER_POINTS_TO_OTHER_WORK"),
                                                ("Volume 2: Check valves", "Tanaka B", "IDENTIFIER_POINTS_TO_OTHER_WORK")])
def test_isbn_of_a_multi_volume_set(run, volume, author, code):
    r = run(f"{author}. Pumps and Valves: {volume}. Wiley; 2009. ISBN 9780000000002", Library())
    assert r["status"] == "METADATA_MISMATCH" and codes(r) == [code]
