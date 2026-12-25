"""Word output: the short report, and a commented copy that leaves the manuscript and its citation fields alone."""
import json
import re
import subprocess
import sys
import zipfile

import pytest
from conftest import ROOT
from cvp.extract import extract
from cvp.worddoc import NS, WordError, _layout

CTYPES = ('<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
RELS = '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>'
MARKS = re.compile(rb'<w:commentRangeStart w:id="\d+"/>|<w:commentRangeEnd w:id="\d+"/><w:r><w:commentReference w:id="\d+"/></w:r>')


def r(t, pr=""):
    return f'<w:r>{pr}<w:t xml:space="preserve">{t}</w:t></w:r>'


def field(text, code=" ADDIN ZOTERO_ITEM CSL_CITATION {} "):
    ch = '<w:r><w:fldChar w:fldCharType="{}"/></w:r>'
    return ch.format("begin") + f"<w:r><w:instrText>{code}</w:instrText></w:r>" + ch.format("separate") + r(text[:1]) + r(text[1:]) + ch.format("end")


def cite_box(text):  # Mendeley Cite
    return f'<w:sdt><w:sdtPr><w:tag w:val="MENDELEY_CITATION_v3_x"/></w:sdtPr><w:sdtContent>{r(text)}</w:sdtContent></w:sdt>'


REFS = ["[1] A. Smith, “Heat transfer in packed beds,” Journal of Heat Transfer, vol. 12, no. 3, pp. 1–9, 2020.",
        "[2] B. Tanaka, “Flow of air in rough pipes,” Journal of Pipes, vol. 2, no. 1, pp. 4–8, 2018."]
BODY = [r("Smith et al. ") + field("[2]") + r(" measured this. Others ") + cite_box("[7]") + r(" did not, see ") + r("[9]") + r(".")]


def make(path, body=BODY, extra=None, box=""):
    ps = [*body, r("References"), *(r(x[:20]) + r(x[20:], "<w:rPr><w:i/></w:rPr>") for x in REFS)]
    doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document xmlns:w="{NS}" xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
           f'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" mc:Ignorable="w14"><w:body>' + "".join(f'<w:p w14:paraId="0{i}"><w:pPr/>{p}</w:p>' for i, p in enumerate(ps)) + box
           + "</w:body></w:document>")
    with zipfile.ZipFile(path, "w") as z:
        for k, v in {"[Content_Types].xml": CTYPES, "word/_rels/document.xml.rels": RELS, "word/document.xml": doc, "word/media/a.bin": "x" * 50, **(extra or {})}.items():
            z.writestr(k, v)
    return path


def audit(src, out, *more, lang="en"):
    p = subprocess.run([sys.executable, str(ROOT / "scripts/cv.py"), "audit", str(src), "--out", str(out), "--offline", "--lang", lang, *more], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return json.loads(next(x for x in p.stdout.splitlines() if x.startswith("{")))


def part(path, name):
    with zipfile.ZipFile(path) as z:
        return z.read(name)


def test_copy_differs_only_by_comment_marks(tmp_path):
    src = make(tmp_path / "ms.docx")
    before = src.read_bytes()
    audit(src, tmp_path / "o")
    copy = tmp_path / "o/ms-comments.docx"
    assert src.read_bytes() == before
    marked = part(copy, "word/document.xml")
    assert MARKS.sub(b"", marked) == part(src, "word/document.xml") and MARKS.search(marked)
    assert part(copy, "word/media/a.bin") == part(src, "word/media/a.bin")
    a, b = extract(src), extract(copy)
    assert a["text"] == b["text"] and a["fields"]["managers"] == b["fields"]["managers"] == ["Mendeley/CSL", "Zotero"]


def test_marks_stay_outside_citation_fields(tmp_path):
    audit(make(tmp_path / "ms.docx"), tmp_path / "o")
    x = part(tmp_path / "o/ms-comments.docx", "word/document.xml").decode()
    first = x[x.index('fldCharType="begin"'):x.index('fldCharType="end"')]
    box = x[x.index("<w:sdt>"):x.index("</w:sdt>")]
    assert "comment" not in first and "comment" not in box
    assert re.search(r'<w:commentRangeStart w:id="\d+"/><w:r><w:fldChar w:fldCharType="begin"/>', x) and re.search(r'<w:commentRangeStart w:id="\d+"/><w:sdt>', x)


def test_comments_say_what_is_wrong(tmp_path):
    audit(make(tmp_path / "ms.docx"), tmp_path / "o")
    c = re.sub(r"<[^>]+>", " ", part(tmp_path / "o/ms-comments.docx", "word/comments.xml").decode())
    assert "[2] is by B. Tanaka" in c and "[7] is cited but is not in the reference list" in c and "[9] is cited" in c and "[1]" in c


def test_existing_comments_are_kept(tmp_path):
    old = f'<w:comments xmlns:w="{NS}"><w:comment w:id="4" w:author="Dosen"><w:p>{r("Bagus")}</w:p></w:comment></w:comments>'
    types = CTYPES.replace("</Types>", '<Override PartName="/word/comments.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"/></Types>')
    src = make(tmp_path / "ms.docx", extra={"word/comments.xml": old, "[Content_Types].xml": types})
    audit(src, tmp_path / "o")
    copy = tmp_path / "o/ms-comments.docx"
    c = part(copy, "word/comments.xml").decode()
    ids = [int(i) for i in re.findall(r'<w:comment w:id="(\d+)"', c)]
    assert old[:-len("</w:comments>")] in c and ids[0] == 4 and min(ids[1:]) == 5 and len(ids) == len(set(ids))
    assert part(copy, "[Content_Types].xml") == part(src, "[Content_Types].xml")


def test_every_mark_has_its_comment(tmp_path):
    audit(make(tmp_path / "ms.docx"), tmp_path / "o", lang="id")
    copy = tmp_path / "o/ms-komentar.docx"
    x, c = part(copy, "word/document.xml").decode(), part(copy, "word/comments.xml").decode()
    ids = [sorted(re.findall(rf'<w:{t} w:id="(\d+)"', s)) for t, s in (("commentRangeStart", x), ("commentRangeEnd", x), ("commentReference", x), ("comment", c))]
    assert ids[0] == ids[1] == ids[2] == ids[3] and ids[0]
    assert "comments.xml" in part(copy, "word/_rels/document.xml.rels").decode() and "/word/comments.xml" in part(copy, "[Content_Types].xml").decode()


def test_text_box_is_not_marked(tmp_path):
    box = f'<w:p><w:r><w:pict><w:txbxContent><w:p>{r("In a box [8].")}</w:p></w:txbxContent></w:pict></w:r></w:p>'
    src = make(tmp_path / "ms.docx", body=[box[len("<w:p>"):-len("</w:p>")], *BODY])
    audit(src, tmp_path / "o")
    x = part(tmp_path / "o/ms-comments.docx", "word/document.xml").decode()
    assert "comment" not in x[x.index("<w:txbxContent>"):x.index("</w:txbxContent>")]


def test_unusual_prefixes_are_refused():
    with pytest.raises(WordError):
        _layout(f'<a:document xmlns:a="{NS}" xmlns:b="{NS}"/>'.encode())


def test_superscript_offsets(tmp_path):
    sup = '<w:rPr><w:vertAlign w:val="superscript"/></w:rPr>'
    src = make(tmp_path / "ms.docx", body=[r("Known") + r("1", sup) + r(",", sup) + r("2", sup) + r(" and ") + r("later") + r(".")])
    d = extract(src)
    for a, b, no, _ in d["fields"]["runs"]:
        assert 0 <= a <= b <= len(d["text"])
    a, b = next((a, b) for a, b, *_ in d["fields"]["runs"] if d["text"][a:b] == "later")
    assert d["text"][a - 5:a] == " and "


def test_report_sorts_the_findings(tmp_path):
    out = audit(ROOT / "examples/demo_references.md", tmp_path / "o", "--responses", str(ROOT / "tests/fixtures/recorded_responses.json"), lang="id")
    assert [w.rsplit("/", 1)[1] for w in out["word"]] == ["report.docx"]
    x = re.sub(r"<[^>]+>", "\n", part(tmp_path / "o/report.docx", "word/document.xml").decode())
    x = re.sub(r"\s*\n\s*", "\n", x)
    assert "\n5\nPerlu diperbaiki\n3\nPerlu dicek\n3\nCocok dengan sumber\n" in x
    for s in ("Artikel sudah ditarik (retraksi)", "DOI tidak terdaftar", "Ini belum tentu karangan", "Halaman: tertulis 91–99, di sumber 19-30."):
        assert s in x


def test_no_comments_option_and_hostile_text(tmp_path):
    bad = "[3] X. Evil, “&lt;w:p&gt; &amp; heat &quot;transfer&quot;,” J. X, vol. 1, p. 2, 2019."
    src = make(tmp_path / "ms.docx", body=[*BODY])
    raw = part(src, "word/document.xml").decode().replace("</w:body>", f"<w:p>{r(bad)}</w:p></w:body>")
    make_parts = {n: part(src, n) for n in zipfile.ZipFile(src).namelist()}
    with zipfile.ZipFile(src, "w") as z:
        for n, b in make_parts.items():
            z.writestr(n, raw if n == "word/document.xml" else b)
    assert len(audit(src, tmp_path / "o")["word"]) == 2
    assert len(audit(src, tmp_path / "p", "--no-comments")["word"]) == 1 and not (tmp_path / "p/ms-comments.docx").exists()


def test_generated_bibliography_is_commented_at_the_citation(tmp_path):
    ch = '<w:r><w:fldChar w:fldCharType="{}"/></w:r>'
    dead = [REFS[0], REFS[1], "[3] C. Wijaya, “Steam in smooth tubes,” Journal of Pipes, vol. 3, no. 1, pp. 5–9, 2019."]
    body = [*BODY, r("References"), ch.format("begin") + "<w:r><w:instrText> ADDIN ZOTERO_BIBL {} </w:instrText></w:r>" + ch.format("separate") + r(dead[0]), r(dead[1]), r(dead[2]) + ch.format("end")]
    src = make(tmp_path / "ms.docx")
    doc = part(src, "word/document.xml").decode()
    start = doc.index("<w:p ")
    doc = doc[:start] + "".join(f"<w:p>{p}</w:p>" for p in body) + "</w:body></w:document>"
    with zipfile.ZipFile(src, "w") as z:
        for k, v in {"[Content_Types].xml": CTYPES, "word/_rels/document.xml.rels": RELS, "word/document.xml": doc}.items():
            z.writestr(k, v)
    audit(src, tmp_path / "o")
    copy = tmp_path / "o/ms-comments.docx"
    x, c = part(copy, "word/document.xml").decode(), re.sub(r"<[^>]+>", "\n", part(copy, "word/comments.xml").decode())
    assert "comment" not in x[x.index("ZOTERO_BIBL"):]
    assert "Entry [2] in the reference list:" in c and "Entry [3] in the reference list:" in c  # [3] is never cited


@pytest.mark.filterwarnings("ignore:Duplicate name")
def test_a_failed_copy_does_not_stop_the_audit(tmp_path):
    src = make(tmp_path / "ms.docx")
    with zipfile.ZipFile(src, "a") as z:
        z.writestr("word/extra.xml", "<a/>")
        z.writestr("word/extra.xml", "<a/>")
    before, out = src.read_bytes(), tmp_path / "o"
    out.mkdir()
    (out / "ms-comments.docx").write_bytes(b"from an earlier run")
    audit(src, out)
    assert (out / "report.docx").exists() and (out / "web_search.json").exists()
    assert not list(out.glob("ms-comments*")) and src.read_bytes() == before
