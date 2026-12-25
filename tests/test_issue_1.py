"""Follow-up of issue 1: notices on possible matches, titles in two languages, titles that a registry cut off."""
import pytest
from conftest import Web, cr
from cvp import report
from cvp.common import language, title_parts, title_relation

ID = "Analisis perpindahan panas pada pipa baja dengan metode elemen hingga"
EN = "Analysis of heat transfer in steel pipes using the finite element method"
RAW = "Smith, A., & Jones, A. (2020). {t}. Journal of Heat Transfer, 12(3), 1–9."
DOI = " https://doi.org/10.1000/x"
NOTICE = [{"type": "retraction", "DOI": "10.1000/r", "updated": {"date-parts": [[2022, 1, 1]]}, "source": "publisher"}]


def codes(r):
    return [f["code"] for f in r["findings"]]


# -- 1. notices on candidates
def test_possible_match_shows_its_retraction(run):
    web = Web(search=[cr(title="Heat transfer in packed beds", **{"updated-by": NOTICE})])
    r = run(RAW.format(t="Heat transfer in packed beds: Trials on 320 pumps"), web)
    assert r["status"] == "AMBIGUOUS" and r["record"] is None and r["integrity"]["status"] == "UNKNOWN"
    assert codes(r) == ["CANDIDATE_HAS_NOTICE"] and "RETRACTED" in r["findings"][0]["detail"] and "not certain" in r["findings"][0]["detail"]
    au = dict(source="m", created="t", results=[r], issues=[], format=[], notes=[], warnings=[], style=None, claims=[])
    assert "CANDIDATE" in report.markdown(au, "en").split("## Citation consistency")[0]


def test_no_notice_for_other_people_or_clean_candidates(run):
    t = "Heat transfer in packed beds: Trials on 320 pumps"
    assert codes(run(RAW.format(t=t), Web(search=[cr()]))) == []
    assert "CANDIDATE_HAS_NOTICE" not in codes(run(RAW.format(t=t), Web(search=[cr(authors=("Tanaka", "Sato"), **{"updated-by": NOTICE})])))


def test_retraction_stays_when_the_title_differs_a_little(run):
    r = run(RAW.format(t="Heat transfer in packed bed") + DOI, Web([cr(**{"updated-by": NOTICE})]))
    assert r["status"] == "METADATA_MISMATCH" and r["integrity"]["status"] == "RETRACTED"


# -- 2. two languages
def test_language_guess():
    assert (language(ID), language(EN), language("Анализ теплообмена в трубах")) == ("id", "en", "other script")
    assert language("Perancangan turbin angin") == "id" and language("Untersuchung der Wärme im Rohr") == "de" and language("Deep learning") in ("en", None)


@pytest.mark.parametrize("cited,recorded", [(ID, EN), (EN, ID)])
def test_doi_with_translated_title_is_not_another_work(run, cited, recorded):
    r = run(RAW.format(t=cited) + DOI, Web([cr(title=recorded, **{"updated-by": NOTICE})]))
    assert r["status"] == "METADATA_MISMATCH" and codes(r) == ["TITLE_IN_OTHER_LANGUAGE"] and r["integrity"]["status"] == "RETRACTED"
    assert not report.proposals([r])


def test_translation_needs_the_other_fields(run):
    for change in (("1–9", "21–29"), ("Smith, A., & Jones, A.", "Tanaka, B."), ("2020", "2011")):
        assert "IDENTIFIER_POINTS_TO_OTHER_WORK" in codes(run((RAW.format(t=ID) + DOI).replace(*change), Web([cr(title=EN)])))


def test_invented_title_in_the_same_language_is_still_another_work(run):
    assert "IDENTIFIER_POINTS_TO_OTHER_WORK" in codes(run(RAW.format(t="Convolutional networks for the monitoring of pumps") + DOI, Web([cr(title=EN)])))


@pytest.mark.parametrize("cited,recorded", [(ID, f"{ID} = {EN}"), (EN, f"{ID} / {EN}"), (f"{ID} = {EN}", f"{ID} [{EN}]"), (ID, f"{ID} [{EN}]")])
def test_title_printed_in_two_languages(run, cited, recorded):
    assert run(RAW.format(t=cited) + DOI, Web([cr(title=recorded)]))["status"] == "VERIFIED"


INVENTED = "A novel method of predicting the price of gold with neural networks"


@pytest.mark.parametrize("cited,recorded", [(f"{ID} = {EN}", EN), (f"{ID} = {EN}", ID), (f"{ID} = {INVENTED}", ID), (f"{INVENTED} = {ID}", ID),
                                            (f"{ID} = {INVENTED}", f"{ID} = {EN}")])
def test_second_title_that_is_not_on_record_is_not_verified(run, cited, recorded):
    r = run(RAW.format(t=cited) + DOI, Web([cr(title=recorded, **{"updated-by": NOTICE})]))
    assert r["status"] == "METADATA_MISMATCH" and codes(r) == ["UNCONFIRMED_SUBTITLE"] and r["integrity"]["status"] == "RETRACTED"
    assert not report.proposals([r])
    assert run(RAW.format(t=cited), Web(search=[cr(title=recorded)]))["status"] == "AMBIGUOUS"


def test_only_two_languages_are_split():
    assert title_parts(f"{ID} = {EN}") == [ID, EN]
    assert title_parts("Heat transfer in packed beds / Trials with the new pumps") == [] and title_parts(ID) == []


# -- 3. registry title cut off
LONG = "Heat transfer in packed beds using a two stage PI method"


@pytest.mark.parametrize("stored", ["Heat transfer in packed beds using a", "Heat transfer in packed beds usi"])
def test_cut_record_is_a_warning(run, stored):
    assert title_relation(LONG, stored) == "cut_record"
    r = run(RAW.format(t=LONG) + DOI, Web([cr(title=stored, **{"updated-by": NOTICE})]))
    assert r["status"] == "METADATA_MISMATCH" and codes(r) == ["RECORD_TITLE_CUT"] and r["integrity"]["status"] == "RETRACTED"
    assert not report.proposals([r])  # never propose the shorter title


def test_cut_record_needs_the_same_people_and_is_never_verified(run):
    r = run(RAW.format(t=LONG).replace("Smith, A., & Jones, A.", "Tanaka, B.") + DOI, Web([cr(title="Heat transfer in packed beds using a")]))
    assert "IDENTIFIER_POINTS_TO_OTHER_WORK" in codes(r)
    assert run(RAW.format(t=LONG), Web(search=[cr(title="Heat transfer in packed beds using a")]))["status"] == "AMBIGUOUS"
