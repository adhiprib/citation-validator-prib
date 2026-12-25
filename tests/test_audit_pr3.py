"""Findings of the second audit of version 1.1.0 (pull request 3 and issue 1). All works are made up."""
import csv
import re
import subprocess
import sys
import zipfile

import pytest
from conftest import ROOT, Web, cr
from cvp import report, worddoc
from cvp.common import container_relation
from cvp.extract import parse_reference
from cvp.web import web_record
from test_web_search import ITEM, PAGE, RAW, T, check
from test_word import RELS, audit, make

RAW_X = "Smith, A., & Jones, A. (2020). Heat transfer in packed beds. {j}, {n}. https://doi.org/10.1000/x"


# -- input files stay as they are
def cli(*args):
    return subprocess.run([sys.executable, str(ROOT / "scripts/cv.py"), *map(str, args)], capture_output=True, text=True)


@pytest.mark.parametrize("name", ["report.docx", "ms.docx"])
@pytest.mark.parametrize("flags", [(), ("--no-comments",)])
def test_manuscript_is_never_overwritten(tmp_path, name, flags):
    src = make(tmp_path / name)
    original = src.read_bytes()
    p = cli("audit", src, "--out", tmp_path, "--offline", *flags)
    assert src.read_bytes() == original
    assert (p.returncode == 0) == (name == "ms.docx")
    if p.returncode:
        assert "choose another output folder" in p.stderr and [f.name for f in tmp_path.iterdir()] == [name]


@pytest.mark.parametrize("name", ["report.md", "audit.json", "audit.csv"])
def test_other_inputs_are_not_overwritten_either(tmp_path, name):
    (tmp_path / name).write_text(RAW, encoding="utf-8")
    (tmp_path / "in.md").write_text(RAW, encoding="utf-8")
    assert cli("audit", tmp_path / "in.md", "--list", "--refs", tmp_path / name, "--out", tmp_path, "--offline").returncode
    assert (tmp_path / name).read_text(encoding="utf-8") == RAW


def test_link_to_the_manuscript_and_single_file_output(tmp_path):
    src = tmp_path / "in.md"
    src.write_text(RAW, encoding="utf-8")
    (tmp_path / "o").mkdir()
    (tmp_path / "o/report.md").symlink_to(src)
    assert cli("audit", src, "--list", "--out", tmp_path / "o", "--offline").returncode
    assert cli("extract", src, "--list", "--out", src).returncode
    assert src.read_text(encoding="utf-8") == RAW


def test_relationship_ids_stay_unique(tmp_path):
    rels = RELS.replace("/>", '><Relationship Id="rIdCitationValidator" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" '
                              'Target="https://example.org" TargetMode="External"/></Relationships>')
    audit(make(tmp_path / "ms.docx", extra={"word/_rels/document.xml.rels": rels}), tmp_path / "out")
    with zipfile.ZipFile(tmp_path / "out/ms-comments.docx") as z:
        ids = re.findall(r'\bId="([^"]+)"', z.read("word/_rels/document.xml.rels").decode())
    assert len(ids) == len(set(ids)) == 2


# -- web pages
@pytest.mark.parametrize("page", [
    "Artikel lain oleh Toto, 2025.\nDaftar Pustaka\n" + RAW,
    "Artikel lain oleh Toto, 2025.\n" + RAW,
    f"Artikel lain. [3] B. Santoso and D. Lestari, “{T},” Jurnal Pangan Contoh, vol. 7, no. 2, pp. 11–19, 2019.",
    f"Artikel lain.\n3. Santoso B, Lestari D. {T}. Jurnal Pangan Contoh. 2019;7(2):11-19.",
    # wrapped lines, and headings with a count
    "Artikel lain\nReferences (12)\n" + RAW, "Artikel lain\nReferences (12)\n" + RAW.replace("). ", ").\n"), "Artikel lain\n" + RAW.replace("). ", ").\n"),
    "Artikel lain\nDaftar Pustaka [12]\n" + RAW, "Artikel lain\n" + RAW.replace(" (2019). ", "\n(2019).\n\n"), "Artikel lain\n[7]\n" + RAW.replace("). ", ").\n"),
    # flattened text
    "Artikel lain\nDaftar Pustaka: " + RAW.replace("). ", ") "), "Artikel lain\nReferences (12): " + RAW, "Artikel lain. Pendahuluan. Daftar Pustaka " + RAW.replace("). ", ") "),
    "Artikel lain " + RAW.replace("(2019). ", "2019 "), "Artikel lain " + RAW.replace("). ", ") "), "Artikel lain\n" + RAW.replace(" (2019). ", "\n(2019) "), f"Artikel lain. Santoso & Lestari. {T}. Jurnal Pangan Contoh 7(2), 2019, 11-19",
    f"Artikel lain\nSantoso B, Lestari D (2019) {T}. Jurnal Pangan Contoh 7(2):11-19",
    f"Artikel lain.\n3. Santoso B, Lestari D.\n{T}. Jurnal Pangan Contoh. 2019;7(2):11-19.",
    f"Artikel lain.\n[3] B. Santoso and D. Lestari,\n“{T},” Jurnal Pangan Contoh, vol. 7, no. 2, pp. 11–19, 2019."])
def test_page_that_only_cites_the_work_is_no_evidence(page):
    assert web_record({**ITEM, "page_text": page})[0] is None
    x = check(items=[{**ITEM, "page_text": page}])
    assert x["status"] != "VERIFIED" and "No change needed" not in report._advice(x, report.T["en"])


@pytest.mark.parametrize("page", [
    PAGE + "\nCara mengutip: " + RAW + "\nReferensi\nToto (2001). Lain.",
    "Beranda / Arsip / Vol 7 No 2 (2019) " + PAGE, "Jurnal Pangan Contoh, Vol. 7, No. 2 (2019).\n" + PAGE, "Diterbitkan: 2019.\n" + PAGE, "Budi Santoso, Dewi Lestari\n" + PAGE,
    RAW.replace("). ", ").\n") + "\n" + PAGE, "Jurnal Pangan Contoh (2019) " + PAGE, "Beranda Arsip Vol 7 No 2 (2019) " + PAGE.replace("\n", " "), "Budi Santoso\nDewi Lestari\n2019-01-05\n" + PAGE,
    "Beranda / Arsip / Vol 7 No 2 (2019)\n" + PAGE.replace(T, T.upper()),
    f"article title: “{T}”\nauthors: Budi Santoso, Dewi Lestari\nJurnal Pangan Contoh, volume 7, issue 2, 2019, pages 11-19"])
def test_page_of_the_work_itself_still_counts(page):
    assert check(items=[{**ITEM, "page_text": page}])["status"] == "VERIFIED"


def test_authors_have_to_stand_near_the_title():
    far = f"{T}\nToto Sutoto\nJurnal Pangan Contoh Vol 7, No 2 (2019) hal. 11-19\n" + "kata " * 350 + "Budi Santoso; Dewi Lestari"
    assert web_record({**ITEM, "page_text": far})[0]["authors"] == []


@pytest.mark.parametrize("family", ["Li", "Ng"])
def test_short_family_name_needs_evidence(family):
    raw = f"{family}, B. (2019). {T}. Jurnal Pangan Contoh, 7(2), 11–19."
    item = {**ITEM, "authors": [{"family": family, "given": "B"}]}
    assert check(raw, items=[{**item, "page_text": T + "\nDewi Sari (2019)"}])["status"] != "VERIFIED"
    assert check(raw, items=[{**item, "page_text": f"{T}\nB. {family}\nJurnal Pangan Contoh 7(2), 2019, 11-19"}])["status"] == "VERIFIED"


# -- names and titles that the record does not confirm
@pytest.mark.parametrize("journal", ["Journal of Heat Transfer: Fictional Reviews", "Journal of Heat Transfer (Clinical Oncology)",
                                     "Journal of Heat Transfer = Fictional Research", "Heat Transfer"])
def test_journal_name_that_is_not_on_record_is_named(run, journal):
    r = run(RAW_X.format(j=journal, n="12(3), 1–9"), Web([cr()]))
    assert (r["status"], r["confidence"], r["unchecked"]) == ("VERIFIED", "medium", ["container"])
    r = run(RAW_X.format(j=journal, n="14(3), 1–9"), Web([cr()]))
    assert {m["field"] for m in r["mismatches"]} == {"container", "volume"}


@pytest.mark.parametrize("cited,recorded,want", [
    ("X Journal (New Series B)", "X Journal (New Series A)", "different"), ("X Journal (Ser. B)", "X Journal (Ser. A)", "different"),
    ("X Journal, Part II", "X Journal, Part I", "different"), ("X Journal (New Series 2)", "X Journal (New Series 1)", "different"),
    ("Acta Fict. B", "Acta Fictiva Section B", "same"), ("Acta Fict. A", "Acta Fictiva Section B", "different"), ("Acta Fictiva", "Acta Fictiva A", "variant"), ("Acta Fict. A", "Acta Fictiva A: Models", "variant"), ("Acta Fict. B", "Acta Fictiva Section B: Models and Data", "variant"), ("X Journal (Ser. B)", "X Journal (Series B)", "same"),
    ("X Journal", "X Journal (New Series A)", "variant"), ("X Journal", "X Journal (Series A)", "variant"), ("X Journal (New Series B)", "X Journal", "different"),
    ("X Journal", "X Journal (New Series)", "same"), ("Journal of Fictions (Series A)", "Journal of Fictions", "different"),
    ("Journal of Fictions A", "Journal of Fictions", "variant"), ("Journal of Fictions B", "Journal of Fictions", "variant"), ("Journal of Fictions a", "Journal of Fictions", "variant"),
    ("Journal of Fictions", "Journal of Fictions A", "variant"), ("Journal of Fictions", "Journal of Fictions Section B", "variant"), ("J. Fict. A", "Journal of Fictions B", "different"),
    ("Physical Review X", "Phys. Rev. X.", "same"), ("Physical Review X", "Phys. Rev. E.", "different"), ("Journal of Fictions A", "Journal of Fictions A", "same"), ("X Journal", "X Journal (e-journal)", "same"), ("Polymers", "Polymers (Basel, Switzerland)", "same"), ("J. Heat Transf.", "Journal of Heat Transfer", "same")])
def test_series_marks(cited, recorded, want):
    assert container_relation(cited, recorded) == want


@pytest.mark.parametrize("journal", ["Journal of Heat Transfer (Series B)", "Journal of Heat Transfer: Section B", "Journal of Heat Transfer (New Series B)"])
def test_other_series_is_another_journal(run, journal):
    r = run(RAW_X.format(j=journal, n="12(3), 1–9"), Web([cr()]))
    assert [(m["field"], m["result"]) for m in r["mismatches"]] == [("container", "major")]


def test_second_title_in_brackets(run):
    t, second = "Effect of temperature on heat transfer in packed beds", "Pengaruh biaya terhadap harga jual di pasar"
    raw = RAW_X.format(j="Journal of Heat Transfer", n="12(3), 1–9").replace("Heat transfer in packed beds", f"{t} [{second}]")
    r = run(raw, Web([cr(title=t)]))
    assert (r["status"], r["confidence"], r["unchecked"]) == ("VERIFIED", "medium", ["bracket_title"])
    assert run(raw, Web([cr(title=f"{t} = {second}")]))["unchecked"] == []


@pytest.mark.parametrize("second", ["Harga saham", "Computer vision for turbulent flows", "Pengaruh kualitas video pada konsumen", "Experimental study of flow in pipes",
                                    "Laporan keuangan dan harga saham", "Internet of things", "Data mining", "Updated models for 3D flow",
                                    "Bahasa Indonesia dalam pendidikan teknik", "In English classrooms"])
def test_short_or_technical_second_title_is_kept(run, second):
    r = run(RAW_X.format(j="Journal of Heat Transfer", n="12(3), 1–9").replace("beds.", f"beds [{second}]."), Web([cr()]))
    assert (r["status"], r["confidence"], r["unchecked"]) == ("VERIFIED", "medium", ["bracket_title"])


def test_brackets_that_belong_to_the_title(run):
    t = "Heat transfer in packed beds of [Cu(NH3)4]"
    r = run(RAW_X.format(j="Journal of Heat Transfer", n="12(3), 1–9").replace("Heat transfer in packed beds", t), Web([cr(title=t)]))
    assert (r["status"], r["confidence"], r["unchecked"]) == ("VERIFIED", "high", [])


# -- what the reader of the reports sees
def reports(x, tmp_path, lang):
    au = {"source": "in.md", "created": "2026-12-25T00:00:00Z", "results": [x], "issues": [], "citations": [], "format": [], "claims": [], "notes": []}
    counts = worddoc.write_report(tmp_path / "r.docx", au, lang)
    report.write_csv(tmp_path / "a.csv", au)
    with zipfile.ZipFile(tmp_path / "r.docx") as z:
        text = re.sub(r"<[^>]+>", "", z.read("word/document.xml").decode())
    with open(tmp_path / "a.csv", encoding="utf-8-sig", newline="") as f:
        return counts, text, next(csv.DictReader(f)), report._advice(x, report.T[lang])


@pytest.mark.parametrize("year", [2020, 2016])
def test_unconfirmed_details_reach_the_reader(run, tmp_path, year):
    raw = RAW_X.format(j="Journal of Heat Transfer: Fictional Reviews", n="12(3), 1–9").replace("beds.", "beds [Pengaruh biaya terhadap harga jual di pasar].")
    x = run(raw, Web([cr(year=year)]))
    counts, text, row, advice = reports(x, tmp_path, "id")
    assert counts["fine"] == 0 and counts["check" if year == 2020 else "fix"] == 1 and "Tidak ada masalah" not in text
    for part in ("tertulis Journal of Heat Transfer: Fictional Reviews, di sumber Journal of Heat Transfer", "tertulis Pengaruh biaya terhadap harga jual di pasar, di sumber tidak ada"):
        assert part in text
    assert "Tiap referensi dihitung sekali" in text
    assert "nama jurnal" in advice and "judul dalam kurung siku" in advice and "Tidak perlu perubahan" not in advice
    assert "No change needed" not in row["recommendation"] and "journal" in row["recommendation"] and "Journal of Heat Transfer: Fictional Reviews → " in row["differences"]


def test_missing_pages_stay_a_footnote_in_any_entry(run, tmp_path):
    for year, group in ((2020, "fine"), (2016, "fix")):
        x = run(RAW_X.format(j="Journal of Heat Transfer", n="12(3), 1–9"), Web([cr(year=year, page=None)]))
        counts, text, row, _ = reports(x, tmp_path, "en")
        assert counts[group] == 1 and "check these yourself: R1 (pages)" in text and "Check by hand: pages." in row["recommendation"]


def test_fields_of_another_work_are_not_listed(run, tmp_path):
    x = run(RAW_X.format(j="Journal of Heat Transfer: Fictional Reviews", n="12(3), 1–9"), Web([cr(title="Growth of maize under drought", authors=("Toto",), page=None)]))
    counts, text, row, _ = reports(x, tmp_path, "en")
    assert counts["fix"] == 1 and "The work was found" not in text and "Check by hand" not in row["recommendation"]


@pytest.mark.parametrize("lang,note,tip", [("id", "Buktinya hanya halaman web", "Buka tautannya"), ("en", "The only evidence is a web page", "Open the link")])
def test_reader_is_asked_to_open_the_only_web_page(run, tmp_path, lang, note, tip):
    counts, text, row, advice = reports(check(items=[ITEM]), tmp_path, lang)
    assert counts["fine"] == 1 and note in text and tip in advice and "No change needed" not in row["recommendation"]
    with zipfile.ZipFile(tmp_path / "r.docx") as z:
        assert ITEM["evidence_url"] in z.read("word/_rels/document.xml.rels").decode()
    full = cr(title=T, authors=("Santoso", "Lestari"), year=2019, journal="Jurnal Pangan Contoh", volume="7", issue="2", page="11-19")
    assert note not in reports(check(web=Web(search=[full]), items=[ITEM]), tmp_path, lang)[1]


def test_clean_entry_needs_no_action(run, tmp_path):
    counts, text, row, _ = reports(run(RAW_X.format(j="Journal of Heat Transfer", n="12(3), 1–9"), Web([cr()])), tmp_path, "en")
    assert counts["fine"] == 1 and "No problems were found" in text and row["recommendation"] == "No change needed."


@pytest.mark.parametrize("note", ["Working paper", "Supplementary material", "Computer software, version 2.0", "updated 2020 Mar 3", "cited 2020 Jan 5; updated 2020 Mar 3", "in Indonesian with English abstract",
                                  "Internet", "Diakses 5 Januari 2020", "Tesis magister, Universitas Contoh", "Unpublished master’s thesis", "Computer software", "J", "PowerPoint slides",
                                  "Doctoral dissertation, Universitas Contoh", "Skripsi, Universitas Contoh", "Data set", "in Indonesian", "Artikel ini dalam bahasa Indonesia"])
def test_document_type_in_brackets_is_no_title(note):
    r = parse_reference(f"Smith, A. (2020). Heat transfer in packed beds [{note}]. Journal of Heat Transfer, 12(3), 1–9.")
    assert r["title"] == "Heat transfer in packed beds" and "bracket_title" not in r


def test_notice_of_an_uncertain_translation_is_only_a_lead(run):
    raw = "Smith, A., & Jones, A. (2020). Pengaruh suhu terhadap aliran air di dalam pipa. Journal of Heat Transfer, 12(3), 1–9."
    r = run(raw, Web(search=[cr(title="Effect of temperature on heat transfer in packed beds", **{"updated-by": [{"type": "retraction", "DOI": "10.1000/notice"}]})]))
    assert r["integrity"]["status"] == "UNKNOWN" and [f["code"] for f in r["findings"]] == ["TITLE_IN_OTHER_LANGUAGE", "CANDIDATE_HAS_NOTICE"]


# -- volume before a number that looks like a year
def test_wrong_volume_before_a_yearlike_number(run):
    r = run(RAW_X.format(j="Journal of Heat Transfer", n="99, 2019"), Web([cr(page="123456")]))
    assert r["status"] == "METADATA_MISMATCH" and [m["field"] for m in r["mismatches"]] == ["volume"] and r["unread"] == ["pages"]


@pytest.mark.parametrize("tail,volume", [("12, 2020", "12"), ("pp. 45, 2020", None), ("12(3), 45, 2020", "12"), ("vol. 12, no. 3, 2020", "12"), ("no. 3, 2020", None)])
def test_only_a_volume_is_read_as_volume(tail, volume):
    assert parse_reference(f"[1] A. Smith, “Heat transfer in packed beds,” J. Heat, {tail}.")["volume"] == volume
