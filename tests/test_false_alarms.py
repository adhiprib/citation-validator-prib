"""False alarms found by the accuracy benchmark. The entries here are invented and are not part of the benchmark set."""
import json

import pytest
from conftest import Web, cr
from cvp.common import container_relation, number_norm
from cvp.extract import parse_reference
from cvp.net import AccessError, Client

TITLE = "Heat transfer in packed beds"


@pytest.mark.parametrize("a,b,event,want", [
    ("Polymers", "Polymers (Basel, Switzerland)", False, "same"), ("Science", "Science (New York, N.Y.)", False, "same"),
    ("Gornyi zhurnal = Mining Journal", "Mining Journal", False, "variant"), ("Mining Journal", "Gornyi zhurnal = Mining Journal", False, "same"), ("Jurnal Ilmiah TEKNO", "TEKNO", False, "variant"),
    ("Jurnal Lentera: Jurnal Kimia dan Terapannya", "JURNAL LENTERA", False, "variant"),
    ("Journal of Physics: Condensed Matter", "Journal of Physics: Conference Series", False, "different"),
    ("Journal of Physics: Condensed Matter", "Journal of Physics", False, "variant"),
    ("Acta Fictiva: Section B", "Acta Fictiva", False, "different"), ("Nuclear Engineering", "Nuclear Engineering and Design", False, "different"),
    ("Proceedings of the Society. Series A, Mathematical, physical and engineering sciences",
     "Proceedings of the Royal Society A: Mathematical, Physical and Engineering Sciences", False, "partial"),
    ("International Conference on Valve Design (ICVD'11)", "2011 International Conference on Valve Design", True, "same"),
    ("Valve Design and Its Applications, 2009. VDA '09", "2009 3rd International Conference on Valve Design and its Applications", True, "partial"),
    ("Valve Design and Its Applications", "2009 3rd International Conference on Valve Design and its Applications", True, "same"),
    ("European Conference on Machine Learning", "International Conference on Machine Learning", True, "different"),
    ("", "TEKNO", False, None)])
def test_container_names(a, b, event, want):
    assert container_relation(a, b, event) == want


RAW = "Smith, A., & Jones, A. (2020). Heat transfer in packed beds. {j}, 12(3), {p}. https://doi.org/10.1000/x"


def fields(r):
    return [(m["field"], m["result"]) for m in r["mismatches"]]


def test_variant_name_needs_another_field(run):
    j = "Jurnal Ilmiah TEKNO"
    assert run(RAW.format(j=j, p="1–9"), Web([cr(journal="TEKNO")]))["status"] == "VERIFIED"
    assert ("container", "minor") in fields(run(RAW.format(j=j, p="1–9"), Web([cr(journal="TEKNO", volume="14")])))
    assert fields(run(RAW.format(j="Plant Methods", p="1–9"), Web([cr(journal="TEKNO")]))) == [("container", "major")]


def test_article_number_against_page_count(run):
    raw = RAW.format(j="Journal of Heat Transfer", p="6293816").replace("10.1000/x", "10.1000/2020/6293816")
    w = lambda page: Web([cr("10.1000/2020/6293816", page=page)])
    assert run(raw, w("1-8"))["status"] == "VERIFIED"
    assert fields(run(raw, w("21-28"))) == [("pages", "major")]
    assert fields(run(raw.replace("6293816. ", "7777777. "), w("1-8"))) == [("pages", "minor")]


def test_number_words():
    assert number_norm("Nr. 463") == "463" and number_norm("Suppl 1") == number_norm("S1") == "s1" and number_norm("B12") == "b12"
    r = parse_reference("[1] A. Sari, “Kendali motor listrik,” J. X, vol. 10, no. Suppl 1, p. S5, 2010.")
    assert (r["issue"], r["pages"]) == ("Suppl 1", "S5")


# -- parser
def test_company_abbreviation_does_not_end_a_title():
    r = parse_reference("Sari, A. (2016). ANALISIS KINERJA PT. MAJU JAYA Tbk DENGAN SCORECARD. Tekno, 12(2), 156–169.")
    assert (r["title"], r["container"]) == ("ANALISIS KINERJA PT. MAJU JAYA Tbk DENGAN SCORECARD", "Tekno")


def test_separate_accents_do_not_split_authors():
    raw = "1. Karim ID, Airimit\u0326oaie TB, Silva A. Vibration control of valves. J Heat. 2016;5(1):1-9."
    r = parse_reference(raw)
    assert [a["family"] for a in r["authors"]] == ["Karim", "Airimi\u021boaie", "Silva"]
    assert r["title"] == "Vibration control of valves"


@pytest.mark.parametrize("raw,title", [
    ("1. Karim ID, Silva A. Origin of “acid spikes” in rain water. J Heat. 2016;5(1):1-9.", "Origin of “acid spikes” in rain water"),
    ("Karim, I. (2016). Origin of “acid spikes” in rain water. J Heat, 5(1), 1–9.", "Origin of “acid spikes” in rain water"),
    ("Karim, I., 2016, “Origin of Acid Spikes,” J Heat, 5(1), pp. 1–9.", "Origin of Acid Spikes"),
    ("Karim ID, Silva A, and Putra B. “Origin of acid spikes.” J Heat 5 (2016): 1–9.", "Origin of acid spikes")])
def test_quotation_marks_inside_a_title(raw, title):
    assert parse_reference(raw)["title"] == title


def test_conference_year_is_not_a_volume():
    r = parse_reference("Karim, I. (2020). Soil loss on slopes. In 20th Scientific GeoConference Proceedings XYZ 2020 (pp. 227–234). https://doi.org/10.1000/y")
    assert (r["volume"], r["issue"], r["pages"], r["container"]) == (None, None, "227–234", "20th Scientific GeoConference Proceedings XYZ")


# -- network
def test_one_failure_does_not_close_a_host():
    n = []

    def flaky(url, h, t):
        n.append(url)
        return (429, {}, b"") if url.endswith("bad") else (200, {}, b"{}")
    c = Client(transport=flaky, sleep=lambda s: None, retries=1)
    for name in ("a", "bad", "b", "bad", "c"):
        if name == "bad":
            with pytest.raises(AccessError):
                c.get("https://doi.org/ra/bad")
        else:
            assert c.get("https://doi.org/ra/" + name)["status"] == 200
    assert not c.down and c.gap["doi.org"] > 0.25


def test_access_errors_are_asked_once_more(tmp_path, monkeypatch):
    import cv
    web, state = Web([cr()]), {"n": 0}

    def late(url, h, t):  # Crossref refuses the first reference, then recovers
        if "api.crossref.org" in url:
            state["n"] += 1
            if state["n"] <= 3:
                return 429, {}, b""
        return web(url, h, t)
    monkeypatch.setattr(cv, "Client", lambda *a, **k: Client(transport=late, sleep=lambda s: None))
    src = tmp_path / "r.md"
    src.write_text("## References\n\n" + RAW.format(j="Journal of Heat Transfer", p="1–9") + "\n", encoding="utf-8")
    cv.main(["audit", str(src), "--out", str(tmp_path / "o"), "--sources", "crossref,openalex"])
    assert json.loads((tmp_path / "o/audit.json").read_text(encoding="utf-8"))["results"][0]["status"] == "VERIFIED"


def test_a_service_that_always_refuses_costs_little_time():
    now, calls = [0.0], []

    def refuse(url, h, t):
        calls.append(now[0])
        now[0] += 0.3
        return 429, {"Retry-After": "30"}, b""
    c = Client(transport=refuse, sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0])
    start, waited = 0.0, 0.0
    for i in range(300):
        start = now[0]
        with pytest.raises(AccessError):
            c.get(f"https://api.openalex.org/works?search={i}")
        waited += now[0] - start
        now[0] += 5  # the other services work on each reference meanwhile
    assert waited < 120 and len(calls) <= 3 + 6


def test_host_that_comes_back_is_used_again():
    now, up = [0.0], [False]
    c = Client(transport=lambda u, h, t: (200, {}, b"{}") if up[0] else (503, {}, b""), sleep=lambda s: None, clock=lambda: now[0])
    with pytest.raises(AccessError):
        c.get("https://doi.org/ra/a")
    up[0] = True
    with pytest.raises(AccessError):
        c.get("https://doi.org/ra/a")
    now[0] = 61
    assert c.get("https://doi.org/ra/a")["status"] == 200 and not c.down


def test_fields_the_record_lacks_are_named(run):
    from cvp import report
    raw = RAW.format(j="Journal of Heat Transfer", p="485–494")
    r = run(raw, Web([cr(page=None)]))
    assert r["status"] == "VERIFIED" and r["unchecked"] == ["pages"] and r["confidence"] == "medium" and "Not confirmed" in r["reason"]
    assert "not confirmed by the record: pages" in report._diff(r, report.T["en"])
    assert run(RAW.format(j="Journal of Heat Transfer", p="1–9"), Web([cr()]))["unchecked"] == []
