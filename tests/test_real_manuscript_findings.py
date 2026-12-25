"""Findings from an audit of a real thesis. Every name and title here is made up."""
import json
import subprocess
import sys

import pytest
from conftest import ROOT, Web, cr
from cvp import report, sources, styles, verify
from cvp.citations import find_citations, link, name_mismatches
from cvp.common import same_words
from cvp.extract import parse_reference
from cvp.plain import problems

LONG = "Heat transfer in packed beds with coated copper spheres and steam"
DOI = " doi: 10.1000/x"


def codes(r):
    return [f["code"] for f in r["findings"]]


def test_cut_title_with_a_damaged_author_list_is_not_another_work(run):
    raw = "Smith A, Hartono B. Heat transfer in packed beds with. Journal of Heat Transfer. 2020;12(3):1-9." + DOI
    r = run(raw, Web([cr(title=LONG)]))
    assert r["status"] == "METADATA_MISMATCH" and "IDENTIFIER_POINTS_TO_OTHER_WORK" not in codes(r)
    assert next(m for m in r["mismatches"] if m["field"] == "authors")["result"] == "major"
    r = run(raw.replace("Smith A, Hartono B", "Tanaka C, Hartono B"), Web([cr(title=LONG)]))
    assert r["status"] == "METADATA_MISMATCH" and "IDENTIFIER_POINTS_TO_OTHER_WORK" not in codes(r)
    ps = problems({"results": [r], "citations": [], "issues": []}, "en")["refs"]["R1"]
    assert [p["kind"] for p in ps] == ["TITLE_CUT", "MISMATCH"] and LONG in ps[0]["text"] and "right DOI" not in str(ps)
    r = run("Tanaka C. Flow of cold water in rough pipes. Journal of Heat Transfer. 2020;12(3):1-9." + DOI, Web([cr(title=LONG)]))
    assert "IDENTIFIER_POINTS_TO_OTHER_WORK" in codes(r)


@pytest.mark.parametrize("raw", ["Tanaka, C. (2011). Heat transfer in packed beds with. Journal of Heat Transfer, 12(3), 44–51.",
                                 "Tanaka, C. (2011). Heat transfer in packed beds with. Journal of Other Things, 7(1), 44–51.",
                                 "Tanaka, C. (2020). Heat transfer in packed beds with. Journal of Heat Transfer, 12(3), 44–51."])
def test_a_few_first_words_do_not_prove_the_doi_right(run, raw):
    gone = cr(title=LONG)
    gone["updated-by"] = [{"type": "retraction", "DOI": "10.1000/r", "source": "publisher"}]
    r = run(raw + DOI, Web([gone]))
    assert "IDENTIFIER_POINTS_TO_OTHER_WORK" in codes(r) and r["integrity"]["status"] != "RETRACTED"
    assert "TITLE_CUT" not in [p["kind"] for p in problems({"results": [r], "citations": [], "issues": []}, "en")["refs"]["R1"]]


def test_common_first_words_do_not_prove_the_doi_right(run):
    r = run("Tanaka, C. (2020). A study of the. Journal of Heat Transfer, 7(1), 44–51." + DOI, Web([cr(title="A study of the flow of steam in long pipes")]))
    assert "IDENTIFIER_POINTS_TO_OTHER_WORK" in codes(r)


def test_cut_title_with_one_right_author_and_a_wrong_year(run):
    r = run("Smith A, Tanaka C. Heat transfer in packed beds with. Journal of Heat Transfer. 2011;12(3):1-9." + DOI, Web([cr(title=LONG)]))
    assert "IDENTIFIER_POINTS_TO_OTHER_WORK" not in codes(r) and {"authors", "year"} <= {m["field"] for m in r["mismatches"] if m["result"] == "major"}


def test_retraction_counts_when_only_the_authors_are_damaged(run):
    gone = cr(title=LONG)
    gone["updated-by"] = [{"type": "retraction", "DOI": "10.1000/r", "source": "publisher"}]
    for title in (LONG, "Heat transfer in packed beds with"):
        r = run(f"Tanaka C. {title}. Journal of Heat Transfer. 2020;12(3):1-9." + DOI, Web([gone]))
        assert r["integrity"]["status"] == "RETRACTED" and r["status"] == "METADATA_MISMATCH"


def test_article_number_against_page_count_is_only_a_check(run):
    r = run(f"Smith A, Jones A. {LONG}. Journal of Heat Transfer. 2020;12(3):1-68." + DOI, Web([cr(title=LONG, page="127")]))
    assert {m["field"]: m["result"] for m in r["mismatches"]} == {"pages": "minor"}


@pytest.mark.parametrize("tail,n", [("vol. 12, no. 3, pp. 1–9, 2020.", 1), ("Universitas Contoh, 2020.", 0), ("Technical report 7, Contoh Laboratory, 2020.", 0), ("2020. https://repository.contoh.ac.id/id/eprint/12/", 0)])
def test_entry_without_journal(tail, n):
    rs = [{"id": "R1", "label": "1", "raw": (raw := f"A. Smith and A. Jones, “{LONG},” {tail}"), **parse_reference(raw)}]
    got = [f for f in styles.validate({"refs": rs, "text": ""}, [], None) if f["code"] == "NO_CONTAINER"]
    assert len(got) == n
    x = {"id": "R1", "label": "1", "raw": raw, "cited": {}, "record": None, "status": "UNVERIFIABLE", "evidence": [], "integrity": {"status": "UNKNOWN"}, "findings": [], "mismatches": [], "comparison": [], "candidates": []}
    kinds = [p["kind"] for p in problems({"results": [x], "citations": [], "issues": [], "format": got}, "id")["refs"]["R1"]]
    assert ("NO_JOURNAL_BARE" in kinds) == bool(n)


def test_missing_journal_is_proposed(run):
    raw = f"A. Smith and A. Jones, “{LONG},” vol. 12, no. 3, pp. 1–9, 2020."
    r = run(raw + DOI, Web([cr(title=LONG)]))
    assert [(p["field"], p["proposed"]) for p in report.proposals([r])] == [("container", "Journal of Heat Transfer")]
    kinds = [p["kind"] for p in problems({"results": [r], "citations": [], "issues": []}, "id")["refs"]["R1"]]
    assert kinds == ["NO_JOURNAL"]
    r = run(raw.replace(" vol. 12", " Journal of Heat Transfer, vol. 12") + DOI, Web([cr(title=LONG)]))
    assert not report.proposals([r])


@pytest.mark.parametrize("cited", ["Coated copper spheres and steam with heat transfer in packed beds", f"{LONG} Perpindahan panas unggun tetap dengan bola tembaga berlapis"])
def test_mixed_up_titles_are_ambiguous_not_missing(run, cited):
    raw = f"Smith, A., & Jones, A. (2020). {cited}. Journal of Heat Transfer, 12(3), 1–9."
    r = run(raw, Web(search=[cr(title=LONG)]))
    assert r["status"] == "AMBIGUOUS" and r["candidates"]
    assert run(raw.replace("Smith, A., & Jones, A.", "Tanaka, C."), Web(search=[cr(title=LONG)]))["status"] == "NOT_FOUND"


def test_same_words_needs_enough_words():
    assert not same_words("heat transfer in beds", "beds in heat transfer") and not same_words(LONG, "Flow of cold water in long rough pipes under load")


def refs(*rows):
    return [{"id": f"R{i}", "label": str(i), "raw": r, **parse_reference(r)} for i, r in enumerate(rows, 1)]


def found(body):
    rs = refs("A. Smith and B. Jones, “Heat transfer in packed beds,” J. X, 2020.", "B. Tanaka, “Flow in rough pipes,” J. Y, 2018.")
    c = find_citations(body, 2)
    link(c, rs)
    return name_mismatches(body, c, rs)


@pytest.mark.parametrize("body,n", [("Menurut Wijaya dan Lestari [2] suhu naik.", 1), ("Penelitian oleh Wijaya dan Lestari [2] lain.", 1), ("Wijaya dan Lestari (2018) [2] meneliti.", 1),
                                    ("Wijaya dan Lestari [2] melaporkan hal ini.", 1), ("Baja dan Tembaga [2] dipakai.", 0), ("Smith dan Jones [1] serta Wijaya dan Lestari [2]\nMetode uji", 1), ("Wijaya dan Lestari [2] serta Smith dan Jones [1]", 1),
                                    ("Smith dan Jones [1]\nBaja dan Tembaga [2]", 0), ("Smith dan Jones [1] memakai Baja dan Tembaga [2]", 0), ("Korelasi Dittus dan Boelter [2] dipakai.", 0), ("Menurut Smith dan Lestari [1] suhu naik.", 0)])
def test_pair_that_is_in_no_entry(body, n):
    out = found(body)
    assert len(out) == n and all(not i["near"] for i in out)


def test_text_is_right_when_the_record_has_the_named_author(tmp_path):
    # The list gives the wrong author. The entry is reported, the sentence is not.
    ms = ("Hartono et al. [1] measured this. Lestari et al. [2] did too.\n\n# References\n\n"
          "[1] B. Tanaka, “" + LONG + ",” Journal of Heat Transfer, vol. 12, no. 3, pp. 1–9, 2020, doi: 10.1000/x.\n"
          "[2] C. Wijaya, “Flow in rough pipes,” J. Y, 2018.\n")
    (tmp_path / "in.md").write_text(ms, encoding="utf-8")
    rows = [{"url": "https://api.crossref.org/works/10.1000/x", "status": 200, "accessed": "2026-12-25T00:00:00Z", "body": {"message": cr(title=LONG, authors=("Hartono", "Jones"))}}]
    (tmp_path / "r.json").write_text(json.dumps(rows), encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT / "scripts/cv.py"), "audit", str(tmp_path / "in.md"), "--out", str(tmp_path / "o"), "--offline", "--responses", str(tmp_path / "r.json")], check=True)
    au = json.loads((tmp_path / "o/audit.json").read_text(encoding="utf-8"))
    assert [i["detail"].split(" et al.")[0] for i in au["issues"] if i["type"] == "NAME_NUMBER_MISMATCH"] == ["the text names Lestari"]
    assert "authors" in [m["field"] for m in au["results"][0]["mismatches"]]


def test_journal_name_inside_the_doi_is_not_a_printed_name(run):
    raw = f"A. Smith and A. Jones, “{LONG},” vol. 12, no. 3, pp. 1–9, 2020"
    web = Web([cr(doi="10.9999/energies123", title=LONG, journal="Energies")])
    for link in (", doi: 10.9999/energies123.", ". https://doi.org/10.9999/energies123"):
        r = run(raw + link, web)
        assert verify.missing_container(r["raw"], r) == "Energies" and not verify.holds_container(r)
    r = run(raw + ", Energies, doi: 10.9999/energies123.", web)
    assert not verify.missing_container(r["raw"], r) and verify.holds_container(r)


@pytest.mark.parametrize("tail,want", [
    ("J. Heat, 25, 101058.", ("25", None, "101058")), ("J. Heat, 25, Article 101058.", ("25", None, "101058")), ("J. Heat, 25(2), Article 12.", ("25", "2", "12")),
    ("J. Heat, 25, e10105.", ("25", None, "e10105")), ("J. Heat, 25, 101-108.", ("25", None, "101-108")), ("J. Heat, 12, 2019.", (None, None, None))])
def test_article_number_after_a_volume_without_issue(tail, want):
    r = parse_reference(f"Smith, A., & Jones, B. (2020). {LONG}. {tail}")
    assert (r["container"], r["volume"], r["issue"], r["pages"]) == ("J. Heat", *want)


@pytest.mark.parametrize("tail,want", [("vol. 25, Art. no. 101058, 2020.", ("25", None, "101058")), ("vol. 25, no. 3, Art. no. 101058, Mar. 2020.", ("25", "3", "101058")),
                                       ("vol. 25, no. 3, 101058, 2020.", ("25", "3", "101058"))])
def test_article_number_in_ieee(tail, want):
    r = parse_reference(f"A. Smith and B. Jones, “{LONG},” J. Heat, {tail}")
    assert (r["volume"], r["issue"], r["pages"]) == want


def test_wrong_article_number_is_reported(run):
    raw = f"Smith, A., & Jones, A. (2020). {LONG}. Journal of Heat Transfer, 25, 101058." + DOI
    r = run(raw, Web([cr(title=LONG, volume="25", issue=None, page="100921")]))
    assert [(m["field"], m["result"]) for m in r["mismatches"]] == [("pages", "major")]


def test_unread_fields_are_named(run):
    r = run(f"Smith, A., & Jones, A. (2020). {LONG}. Journal of Heat Transfer." + DOI, Web([cr(title=LONG)]))
    assert r["unread"] == ["volume", "pages"] and "no value could be read" in r["reason"] and r["confidence"] == "medium"


def test_cut_title_whose_record_is_in_another_script(run):
    raw = "Smith A, Jones A. Heat transfer in. Journal of Heat Transfer. 2020;12(3):1-9." + DOI
    r = run(raw, Web([cr(title="Теплообмен в плотных слоях с медными шарами")]))
    assert codes(r) == ["TITLE_IN_OTHER_LANGUAGE"]


ID = "Sari, A., & Hartono, B. (2020). Pengaruh kecepatan uap terhadap perpindahan panas dalam unggun tetap. Jurnal Contoh Teknik, 12(3), 1–9."


def page(**k):
    r = {"title": "Effect of steam velocity on the heat transfer in packed beds", "authors": [{"family": "Sari", "given": "A."}, {"family": "Hartono", "given": "B."}],
         "years": [2020], "container": ["Jurnal Contoh Teknik"], "volume": "12", "issue": "3", "pages": "1-9", "doi": None, **k}
    return sources.rec("web", {"url": "https://jurnal.contoh.ac.id/1", "accessed": "2026-12-25T00:00:00Z"}, **{"publisher": None, **r})


@pytest.mark.parametrize("change", [{}, {"volume": "13"}, {"pages": "10-19"}, {"years": [2015]}, {"authors": [{"family": "Tanaka", "given": "C."}]},
                                    {"container": ["Jurnal Lain Sekali"]}, {"title": "Kajian kebisingan mesin di bengkel dan pengaruh umur pelat"}])
def test_page_with_the_title_in_another_language(run, change):
    r = run(ID, Web(), leads=[page(**change)], web_note={"outcome": "found"})
    if change:
        assert r["status"] == "UNVERIFIABLE" and "found no page" not in r["reason"] and "does not fit" in r["reason"]
    else:
        assert r["status"] == "METADATA_MISMATCH" and codes(r) == ["TITLE_IN_OTHER_LANGUAGE"]


def test_journal_name_in_another_script(run):
    raw = f"Smith, A., & Jones, A. (2020). {LONG}. Литьё и металлургия, 12(3), 1–9."
    r = parse_reference(raw)
    assert r["container"] == "Литьё и металлургия" and not styles.validate({"refs": [{"id": "R1", "raw": raw, **r}], "text": ""}, [], None)
    assert not run(raw + DOI, Web([cr(title=LONG)]))["mismatches"]  # the record has the name in Latin letters


def test_subspecies_does_not_end_a_title():
    r = parse_reference("Sari, A. (2020). Pertumbuhan Planta exempla (L.) subsp. Minor pada tanah kering. Jurnal Contoh, 11(1), 1–9.")
    assert r["title"].endswith("tanah kering") and r["container"] == "Jurnal Contoh"


def test_record_with_title_and_authors_in_another_script(run):
    raw = "Smith A. Heat transfer in. Journal of Heat Transfer. 2020;12(3):1-9." + DOI
    rec = dict(title="Теплообмен в плотных слоях с медными шарами", authors=("Contoh State University", "Кузнецов"))
    assert codes(run(raw, Web([cr(**rec)]))) == ["TITLE_IN_OTHER_LANGUAGE"]
    assert codes(run(raw, Web([cr(**rec, page="20-29")]))) == ["IDENTIFIER_POINTS_TO_OTHER_WORK"]


@pytest.mark.parametrize("journal", ["Wind Turbine Noise", "Nonlinear Heat", "Nordic Steam"])
def test_word_that_starts_with_no_is_not_an_issue(journal):
    r = parse_reference(f"Smith, A. (2020). {LONG}. {journal}, 45, 150.")
    assert (r["container"], r["volume"], r["issue"], r["pages"]) == (journal, "45", None, "150")
    assert parse_reference(f"A. Smith, “{LONG},” {journal}, vol. 4, no.3, 2020.")["issue"] == "3"


def test_notice_of_a_record_in_another_script_is_named(run):
    rec = cr(title="Теплообмен в плотных слоях с медными шарами", authors=("Кузнецов", "Орлов"))
    rec["updated-by"] = [{"type": "retraction", "DOI": "10.1000/r", "source": "publisher"}]
    r = run(f"Smith, A., & Jones, A. (2020). {LONG}. Journal of Heat Transfer, 12(3), 1–9." + DOI, Web([rec]))
    assert codes(r) == ["TITLE_IN_OTHER_LANGUAGE", "CANDIDATE_HAS_NOTICE"] and r["integrity"]["status"] == "UNKNOWN"
    assert "CANDIDATE_HAS_NOTICE" in [p["kind"] for p in problems({"results": [r], "citations": [], "issues": []}, "id")["refs"]["R1"]]


def test_archive_in_openalex_is_not_the_journal():
    w = lambda kind: {"title": LONG, "primary_location": {"source": {"display_name": "HAL", "type": kind}}}
    e = {"url": "https://api.openalex.org/works", "accessed": "2026-12-25T00:00:00Z"}
    assert sources._openalex_record(w("repository"), e)["container"] == [] and sources._openalex_record(w("journal"), e)["container"] == ["HAL"]


@pytest.mark.parametrize("tail,want", [("13, 1864.", ("13", "1864")), ("13, 2098.", ("13", "2098")), ("13, 2019.", (None, None)), ("13, 1998.", (None, None))])
def test_article_number_that_looks_like_a_year(tail, want):
    r = parse_reference(f"Smith, A., & Jones, B. (2023). {LONG}. J. Heat, {tail}")
    assert (r["year"], r["volume"], r["pages"]) == (2023, *want)


def test_reworded_title_under_the_same_doi(run):
    raw = "Smith, A., & Jones, A. (2020). Heat transfer in packed beds with copper spheres and steam. Journal of Heat Transfer, 12(3), 1–9." + DOI
    r = run(raw, Web([cr(title=LONG + " – a proof of concept")]))
    assert not codes(r) and [(m["field"], m["result"]) for m in r["mismatches"]] == [("title", "minor")]
    for bad in (raw.replace("Smith, A., & Jones, A.", "Tanaka, C."), raw.replace("Heat transfer in packed beds", "Noise of pumps and long pipes")):
        assert "IDENTIFIER_POINTS_TO_OTHER_WORK" in codes(run(bad, Web([cr(title=LONG + " – a proof of concept")])))


def test_journal_in_another_script_beside_a_latin_name(run):
    raw = f"Smith, A., & Jones, A. (2020). {LONG}. Литьё и металлургия, 12(3), 1–9." + DOI
    rec = cr(title=LONG)
    rec["container-title"] = ["Foundry and Metallurgy", "Ливарне виробництво"]
    assert [(m["field"], m["result"]) for m in run(raw, Web([rec]))["mismatches"]] == [("container", "minor")]
    assert [m["result"] for m in run(raw.replace("Литьё и металлургия", "Journal of Steam"), Web([rec]))["mismatches"]] == ["major"]


@pytest.mark.parametrize("cited,recorded", [
    ("Effect of temperature on corrosion of steel", "Effect of pressure on corrosion of steel"),
    ("Effect of temperature on the slow corrosion of coated carbon steel pipes under steam and load", "Effect of pressure on the slow corrosion of coated carbon steel plates under steam and load")])
def test_twin_papers_are_two_works(run, cited, recorded):
    twin = cr(title=recorded)
    twin["updated-by"] = [{"type": "retraction", "DOI": "10.1000/r", "source": "publisher"}]
    r = run(f"Smith, A., & Jones, A. (2020). {cited}. Journal of Heat Transfer, 13(1), 44–59." + DOI, Web([twin]))
    # A title this close was a small difference before too, but the retraction is then only a possibility.
    assert codes(r) == ["CANDIDATE_HAS_NOTICE" if len(cited) > 50 else "IDENTIFIER_POINTS_TO_OTHER_WORK"] and r["integrity"]["status"] == "UNKNOWN"


def test_lone_number_after_the_journal_is_the_volume():
    p = lambda tail: parse_reference(f"Smith, A. (2020). {LONG}. {tail}")
    assert (p("J. Heat, 1136.")["volume"], p("J. Heat, 1136.")["container"]) == ("1136", "J. Heat")
    assert p("J. Heat, 2020.")["volume"] is None and p("J. Heat.")["volume"] is None


def test_reworded_title_with_fewer_authors_and_the_year_of_the_event(run):
    raw = "Smith, A., & Jones, A. (2019). Heat transfer in packed beds with copper spheres and steam. Contoh Steam Conference, 1136." + DOI
    r = run(raw, Web([cr(title=LONG + " – a proof of concept", authors=("Smith", "Jones", "Tanaka"), volume="1136", page="012018")]))
    assert "IDENTIFIER_POINTS_TO_OTHER_WORK" not in codes(r) and ("title", "minor") in [(m["field"], m["result"]) for m in r["mismatches"]]
