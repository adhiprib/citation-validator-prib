"""Problems found when the skill was first used on a real IEEE thesis. All names and entries here are invented."""
import zipfile

import pytest
from conftest import Web, cr
from cvp.citations import find_citations, link, name_mismatches, typed_numbers
from cvp.common import same_person, title_relation
from cvp.extract import extract, parse_reference

REFS = ["[1] A. Ardana and B. Wirya, “Fuzzy charging of lead acid cells,” J. A, vol. 1, no. 1, pp. 1–2, 2019.",
        "[2] C. Halim, D. Moreau, and E. Sato, “Buck converter control,” J. B, vol. 2, no. 1, pp. 3–4, 2020.",
        "[3] F. Okoye, “Thermal model of a cell,” J. C, vol. 3, no. 1, pp. 5–6, 2021."]


def check(body, refs=REFS):
    refs = [{"id": f"R{i}", "label": str(i), "raw": r, **parse_reference(r)} for i, r in enumerate(refs, 1)]
    cites = find_citations(body, len(refs))
    issues = link(cites, refs)
    return cites, name_mismatches(body, cites, refs), issues


# -- names in the sentence
@pytest.mark.parametrize("body,owner", [
    ("Ardana dkk. [2] memakai logika fuzzy.", "R1"),
    ("Penelitian Ardana et al. (2019) [2] memakai logika fuzzy.", "R1"),
    ("Ardana dkk. mengusulkan pengisian bertahap dengan logika fuzzy [3].", "R1"),
    ("Menurut Okoye [1], suhu sel naik.", "R3"),
    ("Ardana and Wirya [3] use fuzzy logic.", "R1"),
    ("Zubair dkk. [2] memakai logika fuzzy.", None)])
def test_name_does_not_fit_number(body, owner):
    _, found, _ = check(body)
    assert [i["type"] for i in found] == ["NAME_NUMBER_MISMATCH"]
    assert (f"is an author of {owner}" in found[0]["detail"]) if owner else ("is an author of" not in found[0]["detail"])


@pytest.mark.parametrize("body", [
    "Ardana dkk. [1] memakai logika fuzzy.", "Halim et al. [1], [2] agree.", "Halim et al. [1]–[3] agree.", "Ardana and Wirya [1] agree.",
    "The board uses an Arduino Mega [2] and Matlab Simulink [3].", "Kendali Proportional dan Integral [2] dipakai.",
    "Pada [1], Ardana dkk. mendapat hasil yang lebih baik daripada [2].", "Ardana dkk. setuju. Model termal dibahas di [3].",
    "Ardana dkk. dan Halim dkk. [2] setuju."])
def test_no_false_name_alarm(body):
    assert check(body)[1] == []


# -- numbers that are not citations
@pytest.mark.parametrize("body", ["Keanggotaan [0, 0,5 ,1] dipakai.", "Himpunan fuzzy [1, 2, 3] dipakai.", "Let x = [1, 5].", "Nilai [1,5, 1,5, 2] dipakai.",
                                  "Pada rentang [2, 7] volt."])
def test_value_sets_are_not_citations(body):
    assert check(body)[0] == []


def test_lists_after_plain_words_stay_citations():
    assert [len(check(b)[0]) for b in ("Range [1, 2, 3].", "Known [1,2, 3].", "Pada rentang [3].")] == [1, 1, 1]


# -- people
@pytest.mark.parametrize("cited,recorded,want", [
    (("Budi", "T."), ("Tran", "Van Budi"), "order"), (("Wei-Lun", "C."), ("Chen", "Wei-Lun"), "order"), (("Budi", "T."), ("Van Budi", "Tran"), "match"),
    (("Budi", "V."), ("Van Budi", "Tran"), "order"), (("Halim", "K."), ("Halim", "Cahya"), "initials"), (("Halim", "C."), ("Halim", "Cahya"), "match"),
    (("Halim", "A."), ("Halim", "Cahya A."), "match"), (("Michael", "J."), ("Brown", "Michael"), "no"), (("Smith", "Michael"), ("Jones", "Michael"), "no"),
    (("Suharto", ""), ("", "Suharto"), "match"), (("Wijaya", "Andi"), ("Andi Wijaya", ""), "match"), (("Márquez", "G."), ("García Márquez", "Gabriel"), "match")])
def test_same_person(cited, recorded, want):
    p = lambda n: {"family": n[0], "given": n[1]}
    assert same_person(p(cited), p(recorded)) == want


RAW = "W. Tran and A. Jones, “{t},” Journal of Heat Transfer, vol. {v}, no. 3, pp. 1–9, 2020, doi: 10.1000/x."
LONG = "Heat transfer in packed beds using a two stage PI method"


def works(title=LONG, **kw):
    w = cr(title=title, **kw)
    w["author"] = [{"family": "Tran", "given": "Wira"}, {"family": "Jones", "given": "A"}]
    return w


def test_swapped_name_is_a_minor_mismatch(run):
    r = run(RAW.format(t=LONG, v=12).replace("W. Tran", "T. Wira"), Web([works()]))
    assert r["status"] == "METADATA_MISMATCH" and [(m["field"], m["result"]) for m in r["mismatches"]] == [("authors", "minor")]
    assert "T. Wira" in r["mismatches"][0]["note"]


# -- titles, volume
def test_cut_off_title_is_not_another_work(run):
    cut = "Heat transfer in packed beds using"
    assert title_relation(cut, LONG) == "truncated" and title_relation(LONG, cut) == "cut_record"
    r = run(RAW.format(t=cut, v=12), Web([works()]))
    assert r["status"] == "METADATA_MISMATCH" and not r["findings"] and [(m["field"], m["result"]) for m in r["mismatches"]] == [("title", "minor")]
    r = run(RAW.format(t=cut, v=12).replace("W. Tran and A. Jones", "B. Other"), Web([works()]))
    # The DOI settles which work it is, so the authors are what is wrong.
    assert r["status"] == "METADATA_MISMATCH" and not r["findings"] and ("authors", "major") in [(m["field"], m["result"]) for m in r["mismatches"]]


def test_leading_zero_in_volume(run):
    assert run(RAW.format(t=LONG, v="06"), Web([works(volume="6", issue="03")]))["status"] == "VERIFIED"
    assert run(RAW.format(t=LONG, v="06"), Web([works(volume="60")]))["status"] == "METADATA_MISMATCH"


def test_short_catalogue_record_is_minor(run):
    rec = {"source": "openlibrary", "evidence_url": "https://openlibrary.org/x", "accessed": "2026-12-25", "title": "Dasar Kendali Mesin", "years": [2015],
           "authors": [{"family": "Widodo", "given": "A."}]}
    raw = "A. Widodo and B. Sari, Dasar Kendali Mesin, 2nd ed. Yogyakarta: Andi, 2015."
    assert [(m["field"], m["result"]) for m in run(raw, manual=[rec])["mismatches"]] == [("authors", "minor")]
    assert [m["result"] for m in run(raw, manual=[{**rec, "source": "publisher"}])["mismatches"]] == ["major"]


# -- parser
@pytest.mark.parametrize("raw,people,title,publisher,edition", [
    ("[1] M. H. Karim, Power Circuits: Devices, and Applications, 3rd ed. Upper River, NJ: Pearson, 2004.", ["Karim"],
     "Power Circuits: Devices, and Applications", "Upper River, NJ: Pearson", "3rd ed."),
    ("[1] A. Widodo and B. Sari, Dasar Kendali Mesin. Yogyakarta: Andi, 2015.", ["Widodo", "Sari"], "Dasar Kendali Mesin", "Yogyakarta: Andi", None)])
def test_ieee_book_without_quotes(raw, people, title, publisher, edition):
    r = parse_reference(raw)
    assert ([a["family"] for a in r["authors"]], r["title"], r["publisher"], r["edition"], r["kind"]) == (people, title, publisher, edition, "book")


def test_unquoted_numeric_article():
    r = parse_reference("[3] A. Smith, B. Jones, Heat transfer in packed beds, J. Heat Transf. 12 (2020) 1–9.")
    assert (r["title"], r["container"], r["volume"], r["pages"], r["kind"]) == ("Heat transfer in packed beds", "J. Heat Transf", "12", "1–9", "article")


def test_single_name_before_initials():
    names = lambda raw: [(a["family"], a["given"]) for a in parse_reference(raw)["authors"]]
    assert names("[1] Suryadi, R. Wulan, “Kendali motor listrik,” J. X, vol. 1, no. 2, pp. 1–9, 2019.") == [("Suryadi", ""), ("Wulan", "R.")]
    assert names("Smith, J. Robert, and Ann Lee. “Flow in pipes.” J. Flow 3, no. 2 (2010): 5–9.") == [("Smith", "J. Robert"), ("Lee", "Ann")]


def test_membership_grade_is_not_an_author():
    raw = "[1] A. Sari, S. Member, B. Lee, Fellow, IEEE, and C. Putra, “Kendali motor listrik,” J. X, vol. 1, no. 2, pp. 1–9, 2019."
    assert [a["family"] for a in parse_reference(raw)["authors"]] == ["Sari", "Lee", "Putra"]
    issue = next(i for i in check("Teks [1].", [raw])[2] if i["type"] == "NOT_AN_AUTHOR")
    assert issue["ref"] == "R1" and "S. Member" in issue["detail"]


@pytest.mark.parametrize("rest,volume,issue", [("J. X, no. 5, pp. 1–9, 2019.", None, "5"), ("J. X, 2019, pp. 1–9.", None, None), ("J. X, vol. , no. 5, pp. 1–9, 2019.", None, "5"),
                                               ("J. X, vol. 2019, no. 7, pp. 1–9, 2019.", "2019", "7")])
def test_missing_volume_stays_empty(rest, volume, issue):
    r = parse_reference("[1] A. Sari, “Kendali motor listrik,” " + rest)
    assert (r["container"], r["volume"], r["issue"], r["pages"]) == ("J. X", volume, issue, "1–9")


def test_same_title_other_authors():
    twin = "[2] G. Lain and H. Beda, “Fuzzy charging of lead acid cells,” J. Z, vol. 9, no. 1, pp. 1–2, 2021."
    assert "SAME_TITLE_OTHER_AUTHORS" in [i["type"] for i in check("Teks [1], [2].", [REFS[0], twin])[2]]


# -- DOCX fields
def test_typed_number_next_to_live_fields(tmp_path):
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    t = lambda s: f"<w:r><w:t xml:space='preserve'>{s}</w:t></w:r>"
    ch = lambda k: f"<w:r><w:fldChar w:fldCharType='{k}'/></w:r>"
    field = lambda code, s: ch("begin") + f"<w:r><w:instrText>{code}</w:instrText></w:r>" + ch("separate") + t(s) + ch("end")
    box = f"<w:sdt><w:sdtPr><w:tag w:val='MENDELEY_CITATION_v3_abc'/></w:sdtPr><w:sdtContent>{t('[2]')}</w:sdtContent></w:sdt>"
    body = (f"<w:p>{t('Satu ')}{field('ADDIN CSL_CITATION {}', '[1]')}{t(' dua ')}{box}{t(' tiga ')}{field(' REF _Ref1 ', '[3]')}{t(' empat [2].')}</w:p>"
            f"<w:p>{t('Daftar Pustaka')}</w:p>" + "".join(f"<w:p>{t(r)}</w:p>" for r in REFS))
    p = tmp_path / "a.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", f"<w:document xmlns:w='{ns}'><w:body>{body}</w:body></w:document>")
    d = extract(p)
    c = find_citations(d["body"], 3)
    assert [i["citation"] for i in typed_numbers(c, d["fields"])] == ["C4"] and len(c) == 4
    assert typed_numbers(c, None) == [] and len(typed_numbers(c, {"managers": ["Word"], "live": []})) == 1
