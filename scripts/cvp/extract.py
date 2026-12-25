"""Read a document, find its reference list, and parse each entry. The raw text is never altered."""
import json
import pathlib
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

from .common import clean_doi, injection_flags

HEADING = re.compile(r"^\s{0,3}(?:#{1,6}\s*)?(?:\*\*)?(?:[\dIVX]+[.)]?\s+)?(references|reference list|bibliography|works cited|"
                     r"literature cited|daftar pustaka|daftar rujukan|daftar referensi|referensi|kepustakaan|rujukan)"
                     r"\s*:?(?:\*\*)?\s*$", re.I | re.M)
TAIL = re.compile(r"^\s{0,3}(?:#{1,6}\s+\S.*|(?:\*\*)?(?:appendix|appendices|lampiran|biodata|acknowledge?ments?|"
                  r"ucapan terima kasih|supplementary)\b.{0,60})$", re.I | re.M)
LABEL = re.compile(r"^\s*(?:\[(\d{1,3})\]|\((\d{1,3})\)|(\d{1,3})[.)])\s+")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


# -- documents ------------------------------------------------------------------
_MANAGERS = (("ZOTERO", "Zotero"), ("CSL_CITATION", "Mendeley/CSL"), ("MENDELEY_CITATION", "Mendeley/CSL"), ("EN.CITE", "EndNote"), ("CITATION ", "Word"))


def _manager(code):
    return next((name for tag, name in _MANAGERS if tag in code), None)


def _docx(path):
    """Return (text, notes, fields); fields = {"managers", "live": [start, end] of text inside citation or REF fields,
    "runs": [start, end, number of the w:r element in the file, number of the paragraph] for each piece of text}."""
    notes = []
    with zipfile.ZipFile(path) as z:
        info = z.getinfo("word/document.xml")
        if info.file_size > 80_000_000:
            raise ValueError("document.xml is too large")
        xml = z.read(info)
    if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
        raise ValueError("DOCX contains a DTD; refused")
    root = ET.fromstring(xml)
    lines, masks, managers, boxed = [], [], set(), set()
    for el in root.iter():  # Mendeley Cite uses content controls, some tools use simple fields
        code = el.get(W + "instr", "") if el.tag == W + "fldSimple" else ""
        if el.tag == W + "sdt":
            tag = el.find(f"{W}sdtPr/{W}tag")
            code = tag.get(W + "val", "") if tag is not None else ""
        if _manager(code) or re.match(r"\s*REF\s", code):
            managers.update(filter(None, [_manager(code)]))
            boxed.update(id(r) for r in el.iter(W + "r"))
    number = {id(r): i for i, r in enumerate(root.iter(W + "r"))}
    runs, offset = [], 0
    stack = []  # open complex fields; they may span runs and paragraphs
    for pno, p in enumerate(root.iter(W + "p")):
        buf, mask, here = [], [], []
        for r in p.iter(W + "r"):
            for x in r:
                if x.tag == W + "fldChar" and x.get(W + "fldCharType") == "begin":
                    stack.append("")
                elif x.tag == W + "fldChar" and x.get(W + "fldCharType") == "end" and stack:
                    stack.pop()
                elif x.tag == W + "instrText":
                    if stack:
                        stack[-1] += x.text or ""
                    managers.update(filter(None, [_manager(stack[-1] if stack else x.text or "")]))
            live = id(r) in boxed or any(_manager(c) or re.match(r"\s*REF\s", c) for c in stack)
            t = "".join((x.text or "") if x.tag == W + "t" else ("\t" if x.tag == W + "tab" else "\n" if x.tag == W + "br" else "")
                        for x in r)
            va = r.find(f"{W}rPr/{W}vertAlign")
            if va is not None and va.get(W + "val") == "superscript" and re.fullmatch(r"[\d,\s–-]+", t):
                t = f"^{t}^"
            here.append((sum(map(len, buf)), len(t), number[id(r)]))
            buf.append(t)
            mask.append(("1" if live else "0") * len(t))
        line, mask = "".join(buf), "".join(mask)
        gone = [m.start() for m in re.finditer(r"\^\^", line)]
        moved = lambda k: k - sum(min(2, max(0, k - g)) for g in gone)
        runs += [[offset + moved(a), offset + moved(a + n), no, pno] for a, n, no in here if n]
        for m in reversed(list(re.finditer(r"\^\^", line))):
            mask = mask[:m.start()] + mask[m.end():]
        lines.append(line.replace("^^", ""))
        masks.append(mask)
        offset += len(lines[-1]) + 1
    if managers:
        notes.append("Live citation fields found (" + ", ".join(sorted(managers)) + "). This tool never edits the original DOCX; "
                     "change the style inside that reference manager.")
    live = [[m.start(), m.end()] for m in re.finditer("1+", "0".join(masks))]
    return "\n".join(lines), notes, {"managers": sorted(managers), "live": live, "runs": runs}


def _pdf(path):
    try:
        import pypdf
    except ImportError as e:
        raise SystemExit("Reading PDF needs pypdf (pip install pypdf), or pass the text as .txt") from e
    pages = [p.extract_text() or "" for p in pypdf.PdfReader(str(path)).pages]
    notes = ["Text came from a PDF: columns, hyphenation and superscripts may be damaged. Check parsed fields."]
    if sum(map(len, pages)) < 200:
        notes.append("Almost no text layer: the PDF is probably a scan and needs OCR first.")
    return re.sub(r"(\w)-\n(\w)", r"\1\2", "\n".join(pages)), notes, None


def read_text(path):
    path = pathlib.Path(path)
    ext = path.suffix.lower()
    if ext == ".docx":
        return _docx(path)
    if ext == ".pdf":
        return _pdf(path)
    return path.read_text(encoding="utf-8-sig", errors="replace"), [], None


# -- one reference ---------------------------------------------------------------
_INI = r"(?:[A-Z]\.[ -]?)+"
_SUR = r"(?:(?:van|von|de|der|den|di|da|la|le|el|al|bin|binti)[ -])*[^\W\d_a-z][\w'’\-]*(?: [^\W\d_a-z][\w'’\-]+){0,2}"
_VANC = re.compile(rf"^((?:{_SUR} [A-Z]{{1,3}}(?:, ?|\. )(?:[^\W\d_A-Z][\w'’\-]+ [A-Z]{{1,3}}(?:, |\. ))*)+(?:et al\.?,? |dkk\.?,? )?)")
_NATURE = re.compile(rf"^((?:{_SUR}, {_INI}(?:, ?| ?& ?| and |; ?|(?=et al)| )?)+(?:et al\.? ?)?)")


# "A. Sari, S. Member, IEEE": membership grades that reference managers copy from IEEE bylines.
_GRADE = re.compile(r"(?:(?:Graduate|Student|Senior|Life|Associate|Assoc\.|Grad\.|Stud\.|Sr\.|[A-Z]\.) ?)*(?:Member|Fellow)|(?:IEEE|IET|ASME|ACM)", re.I)


def _authors(text, initials_first=False):
    """Return (list, truncated). initials_first: the entry follows IEEE order, so a comma separates people."""
    text = re.sub(r"[*_]", "", text).strip(" .,;:")
    text = re.sub(r"\((?:eds?|ed|penyunting)\.?\)", "", text, flags=re.I)
    trunc = bool(re.search(r"\b(et al|dkk)\b|\.\s?\.\s?\.|…", text))
    text = re.sub(r",?\s*\b(et al|dkk)\b\.?", "", text).replace("…", ",")
    text = re.sub(r"\.\s?\.\s?\.", ",", text)
    if not text or len(text) > 1500:
        return [], trunc
    out = []
    if ";" in text:
        for p in text.split(";"):
            fam, _, giv = p.strip(" ,&").partition(",")
            if fam:
                out.append({"family": fam.strip(), "given": giv.strip()})
        return out, trunc
    m = re.fullmatch(r"([^\W\d_][\w'’\-]+) (?:&|and|dan) ([^\W\d_][\w'’\-]+)", text)
    if m:  # "Sandra and Yusri": two people with one name each
        return [{"family": m[1], "given": ""}, {"family": m[2], "given": ""}], trunc
    text = re.sub(r"\s*,?\s*(?:&|\band\b|\bdan\b)\s*", ", ", text)
    parts = [p.strip() for p in text.split(",") if p.strip()]
    is_ini = lambda s: bool(re.fullmatch(r"(?:[A-Z]\.?[ -]?){1,4}", s))
    i = 0
    while i < len(parts):
        p = parts[i]
        m = re.fullmatch(r"(.+?) ([A-Z]{1,3})", p)
        lead = re.fullmatch(rf"({_INI})\s*(.+)", p)
        if i + 1 < len(parts) and is_ini(parts[i + 1]) and not lead:
            out.append({"family": p, "given": parts[i + 1]})
            i += 2
            continue
        if lead:
            out.append({"family": lead[2], "given": lead[1].strip()})
        elif m:
            out.append({"family": m[1], "given": m[2]})
        elif i == 0 and len(parts) > 1 and " " not in p and not (initials_first and re.match(_INI, parts[1])):  # "LeCun, Yann, and Yoshua Bengio"
            out.append({"family": p, "given": parts[1]})
            i += 2
            continue
        elif " " in p and len(p.split()) <= 4 and out:
            w = p.split()
            out.append({"family": w[-1], "given": " ".join(w[:-1])})
        else:
            out.append({"family": p, "given": ""})
        i += 1
    return out, trunc


def _cut_title(s):
    """Title up to the first sentence end that is not an abbreviation or an initial."""
    for m in re.finditer(r"[.?!](?=\s|$)", s):
        before = s[:m.start()]
        if m.group() == "." and re.search(r"(?:\b[A-Z]|\b(?:vol|no|ed|eds|vs|dr|st|jr|sp|spp|subsp|ssp|var|approx|dll|dkk))$|\bPT$", before, re.I if len(before) > 1 and before[-2:].islower() else 0):
            continue
        return (before + (m.group() if m.group() in "?!" else "")).strip(), s[m.end():].strip()
    return s.strip(), ""


_IEEE_HEAD = re.compile(rf"^((?:{_INI}{_SUR}(?:, (?:Jr|Sr|Eds?)\.?)?(?:,? (?:and|dan|&) |, ))+(?:et al\.?,? |dkk\.?,? )?|{_INI}{_SUR},? (?:et al|dkk)\.?,? )(?=[^\W\d_])")
_PUBLISHER = re.compile(r"\b(?:publishing|publishers?|verlag|press|penerbit|publikasi)$|^(?:springer|elsevier|wiley|crc press)\b[^:]*$", re.I)
_EDITION = re.compile(r",\s*(?=(?:\d+(?:st|nd|rd|th)|rev\.|revised|second|third|fourth|fifth|edisi|ed\.|vol\.)(?:\s|$))", re.I)


def _unquoted(s):
    """Title and rest of an entry without quotation marks: an IEEE book, or an article 'title, J. Abbr. 12 (2020) 1-9'."""
    m = re.match(r"(.{6,300}), ([^,]{2,80} \d{1,4} ?\((?:1[6-9]|20)\d{2}\).*)$", s)
    if m:
        return m[1], m[2]
    m = _EDITION.search(s)
    title, rest = _cut_title(s)
    if m and m.start() <= len(title):
        return s[:m.start()], s[m.end():]
    if not rest:  # "Title, Publisher, 2004" or "Title, 2004"
        m = re.match(r"(.+?), ((?:[^,]+, )?(?:1[6-9]|20)\d{2}.*)$", s)
        if m:
            return m[1], m[2]
    return title, rest


_ARTICLE_NO = re.compile(r"(?:(?<![\w(–-])(?<!no\. )(?<!no\.)(?P<vol>(?!(?:1[6-9]|20)\d{2}\b)\d{1,4})|\)|\bno\.? ?\w{1,6}|(?<=, )(?:1[6-9]|20)\d{2})(?P<art>(?:,\s*|\s+)"
                         r"(?:(?:art(?:icle)?\b\.?\s*(?:id\b|no\b\.?|number\b)?\s*)(?P<a>[a-z]{0,2}\d{1,9})|(?P<b>[a-z]?(?!(?:1[6-9]|20)\d{2}\b)\d{3,9})))"
                         r"(?=[.,;\s]*(?:$|\(?(?:1[6-9]|20)\d{2}\b|(?-i:[A-Z])))", re.I)

_YEARLIKE_NO = re.compile(r"(?<![\w(–-])(?P<vol>(?!(?:1[6-9]|20)\d{2}\b)\d{1,4})(?P<art>, ?(?P<a>(?!))?(?P<b>(?:1[6-9]|20)\d{2}))[.\s]*$")


# Notes in square brackets after a title, as whole phrases. Anything else there may be a second title.
_LANGUAGE = (r"(?:indonesian?|inggris|english|melayu|malay|jawa|javanese|sunda|arab|arabic|belanda|dutch|jerman|german|perancis|prancis|french|spanyol|spanish|portugis|portuguese|"
             r"italia|italian|rusia|russian|ukrainian|polish|czech|turki|turkish|persian|farsi|jepang|japanese|korea|korean|mandarin|cina|tionghoa|chinese|thai|vietnam|vietnamese)")
_DATE = r"(?:(?:\d{1,4}|jan\w*|feb\w*|peb\w*|mar\w*|apr\w*|mei|may|june?|juni|july?|juli|agu\w*|agt|aug\w*|sep\w*|o[kc]t\w*|nov\w*|de[sc]\w*|on|pada|tanggal|cited|updated)\b[\s.,;:/-]*)+"
_NOTE = re.compile(
    r"(?:(?:un)?published |unpublished |(?:doctoral|doctor.?s?|master.?s?|bachelor.?s?|undergraduate|ph\.? ?d\.?|m\.? ?sc\.?|honou?rs) )*"
    r"(?:skripsi|tesis|disertasi|thesis|dissertation)(?: (?:sarjana|magister|doktor(?:al)?|s[123]|program\b.*|universit.*|institut.*|politeknik.*|tidak (?:di)?(?:terbitkan|publikasikan)))?(?:\s*[,;(].*)?"
    r"|(?:raw )?data ?sets?|data|(?:computer |mobile |perangkat )?(?:software|lunak|programs?|code|apps?)(?: manual)?(?:,? \(?(?:version|versi|ver\.?|v\.?) ?\d[\d.]*\)?)?|(?:youtube |online )?video(?: file| recording)?|film|motion picture|(?:audio )?podcast(?: episode)?"
    r"|audio(?: file)?|internet|online|on-?line|daring|preprints?|(?:unpublished |submitted )?manuscripts?(?: (?:submitted for publication|in preparation|in press))?|naskah"
    r"|(?:conference |oral )?(?:papers?|posters?|slides?|presentations?|sessions?|abstracts?|presentation|abstrak|makalah|presentasi)(?: presentation| session)?|(?:powerpoint|lecture) (?:slides|presentation|notes)|pdf"
    r"|review of the (?:book|film|article)\b.*|book review|resensi buku|review|editorial|letter(?: to the editor)?|(?:technical |annual )?report|laporan(?: teknis| tahunan| akhir)?"
    r"|(?:working|discussion|white) paper|kertas kerja|(?:supplementary|supplemental|supporting) (?:materials?|information|data|files?)|materi (?:pelengkap|tambahan)|technical note|catatan teknis"
    r"|press release|siaran pers|web ?(?:page|site)|halaman web|blog post|erratum|corrigendum|retracted(?: article)?|withdrawn|in press|(?:translated|diterjemahkan)(?: (?:from|dari)(?: bahasa)? " + _LANGUAGE + r")?|terjemahan"
    r"|(?:cited|accessed|diakses|updated|diperbarui)\b(?=.*\d)[\s:]*" + _DATE + r"|"
    r"(?:(?:article|artikel|text|paper|abstract)(?: ini)? )?(?:(?:in|dalam|bahasa|dalam bahasa) )?" + _LANGUAGE
    + r"(?:,?(?: with| and| dan| dengan)?(?: an?)?(?: abstrak| ringkasan)?(?: bahasa)? " + _LANGUAGE + r"(?: abstracts?| summary)?)?"
    + r"|[a-z]{1,2}(?:/[a-z]{2})?", re.I)


def kind_of(raw):
    r = raw.lower()
    if re.search(r"\b(skripsi|tesis|disertasi|thesis|dissertation)\b", r):
        return "thesis"
    if re.search(r"\b(undang-undang|peraturan (pemerintah|presiden|menteri|kepala|badan|daerah|bapeten)|keputusan (presiden|menteri|kepala)|"
                 r"perka bapeten|perpres|permen\w*|lembaran negara|uu no)", r):
        return "regulation"
    if re.search(r"arxiv|biorxiv|medrxiv|preprint|ssrn", r):
        return "preprint"
    if re.search(r"\b(prosiding|proceedings|proc\.|conference|konferensi|symposium|congress|kongres|general assembly|seminar nasional)", r):
        return "proceedings"
    if re.search(r"\b(technical report|tech\. rep|laporan|report no|iaea-tecdoc|nureg|safety series|safety standards)", r):
        return "report"
    if re.search(r"\bisbn\b|\b(\d+(st|nd|rd|th) ed|edisi|edition)\b|\b(press|wiley|penerbit|springer-verlag|mcgraw)\b", r) \
            and not re.search(r"\d+\s?\(\d+\)|vol\.", r):
        return "book"
    if re.search(r"accessed|diakses|retrieved from", r) and not re.search(r"doi", r):
        return "webpage"
    return "article"


def parse_reference(raw):
    s = LABEL.sub("", raw.strip())
    s = unicodedata.normalize("NFC", " ".join(s.split()))  # fields only: raw keeps separate accents as they are
    f = dict(authors=[], authors_truncated=False, year=None, year_suffix="", title=None, container=None, volume=None,
             issue=None, pages=None, doi=clean_doi(s), url=None, arxiv=None, pmid=None, isbn=None, kind=kind_of(s), parse_notes=[])
    m = re.search(r"https?://[^\s>\]]+", s)
    if m and "doi.org/" not in m.group():
        f["url"] = m.group().rstrip(".,;)")
    m = re.search(r"arxiv[:./\s]*(?:abs/|pdf/)?(\d{4}\.\d{4,5}(?:v\d+)?)", s, re.I)
    f["arxiv"] = m[1] if m else None
    m = re.search(r"PMID:?\s*(\d{4,9})", s, re.I)
    f["pmid"] = m[1] if m else None
    m = re.search(r"ISBN(?:-1[03])?:?\s*([\dXx][\dXx\- ]{8,16}[\dXx])", s)
    f["isbn"] = re.sub(r"[^\dXx]", "", m[1]).upper() if m else None
    body = re.sub(r"(?:https?://|doi:?\s*|arxiv:?\s*|ISBN\S*\s*)\S+", " ", s, flags=re.I)
    body = " ".join(re.sub(r"\b10\.\d{4,9}/\S+", " ", body).split())
    plain = re.sub(r"[*_]", "", body)

    y = (re.search(r"\((?:[A-Za-z]+\.?\s+)?((?:1[6-9]|20)\d{2})([a-z])?(?:,[^)]*)?\)", plain)
         or re.search(r"(?<=\. )((?:1[6-9]|20)\d{2})([a-z])?(?=[;.\s:])", plain))
    if not y:
        ys = [m for m in re.finditer(r"(?<![\d–-])((?:1[6-9]|20)\d{2})([a-z])?(?![\d–-])", plain)]
        y = ys[-1] if ys else None
    if y:
        f["year"], f["year_suffix"] = int(y[1]), y[2] or ""

    rest, ieee = "", None
    q = re.search(r"[“\"„]([^”\"]{6,400})[”\"]", plain) or re.search(r"(?<=[\s,])[‘']([^’']{6,400})[’'](?=[\s,.])", plain)
    apa = re.match(r"^(.{2,900}?)[.,]?\s*\((?:[A-Za-z]+\.?\s+)?(?:1[6-9]|20)\d{2}[a-z]?(?:,[^)]*)?\)[.,:]?\s*(.+)$", plain)
    # "Smith J. Origin of "acid spikes" in rain. J X.": quotation marks inside a title, not around it.
    lead = q and (_VANC.match(plain) or re.match(r"^[^“\"„]{2,900}?\((?:1[6-9]|20)\d{2}[a-z]?\)", plain[:q.start()]))
    if lead and lead.end() <= q.start():
        between = re.sub(r"\b(?:and|dan|et al|dkk|eds?|in)\b|[^\W\d_][\w'’\-]* [A-Z]{1,3}\b", " ", plain[lead.end():q.start()])
        if re.search(r"[^\W\d_]{2,}", between):
            q = None
    if q:
        f["title"] = q[1].strip(" ,.")
        head, rest = plain[:q.start()], plain[q.end():]
        head = re.sub(r"[,(\s]*(?:1[6-9]|20)\d{2}[a-z]?\)?[.,\s]*$", "", head)
    elif apa and len(apa[2]) > 12 and not re.match(r"^\W*$", apa[2]) and not _NATURE.fullmatch(apa[1] + " ") is None \
            or apa and len(apa[2]) > 12 and not re.search(r"\d", apa[1]):
        head = apa[1]
        f["title"], rest = _cut_title(apa[2])
    else:
        m = _VANC.match(plain) or _NATURE.match(plain)
        ieee = None if m else _IEEE_HEAD.match(plain)
        if ieee:
            head = ieee[1]
            f["title"], rest = _unquoted(plain[ieee.end():])
        elif m:
            head = m[1]
            tail = plain[m.end():]
            f["title"], rest = _cut_title(re.sub(r"^\(?(?:1[6-9]|20)\d{2}[a-z]?\)?[.,]?\s*", "", tail))
        else:
            head, tail = _cut_title(plain)
            tail = re.sub(r"^\(?(?:1[6-9]|20)\d{2}[a-z]?\)?[.,]\s*", "", tail)
            f["title"], rest = _cut_title(tail)
            f["parse_notes"].append("author/title boundary guessed")
    f["not_authors"] = [p.strip() for p in re.split(r",| and | & |;", head) if _GRADE.fullmatch(p.strip())]
    if f["not_authors"]:
        head = re.sub(r"\s+(?:and|&)\s+", ", ", head)
        head = ", ".join(p.strip() for p in head.split(",") if p.strip() and not _GRADE.fullmatch(p.strip()))
    # Before a quoted title IEEE writes a comma, Chicago a full stop.
    f["authors"], f["authors_truncated"] = _authors(head, ieee or bool(q and plain[:q.start()].rstrip().endswith(",")))
    m = re.search(r"\s*\[([^\]]*)\]$", f["title"] or "")
    f["title"] = (f["title"] or "")[:m.start() if m else None].strip(" .,") or None
    if m and re.search(r"[^\W\d_]", m[1]) and not _NOTE.fullmatch(m[1].strip(" .,")):  # not "[Doctoral dissertation, ...]" or "[in Indonesian]"
        f["bracket_title"] = m[1].strip(" .,")

    # "25, 101058", "25, Article 101058", "vol. 25, Art. no. 101058": an article number after the volume, no issue, no page range.
    number = _ARTICLE_NO.search(rest)
    if not number and f["year"]:  # "13, 1864" in an entry of 2023: a number like a year, but too early or too late to be one
        m = _YEARLIKE_NO.search(rest)
        number = m if m and (int(m["b"]) < 1900 or int(m["b"]) > f["year"] + 1) else None
    printed, rest = rest, rest[:number.start("art")] + rest[number.end("art"):] if number else rest
    m = (re.search(r"\bvol(?:ume)?\.?\s*(\d\w*|[IVXLC]+\b|[A-Z]\d+)", rest, re.I) or re.search(r"(?<!\d)(\d{1,4}), no\. ?\d", rest, re.I) or re.search(r"(?<![\d(–-])(\d{1,4})\s?\(\s?(?!(?:19|20)\d{2}\)|pp?\.|hlm|hal)[\w\-–/ .]{1,12}\)", rest)
         or re.search(r";\s?(\d{1,4})\s?[:(]", rest) or re.search(r"(?<!\d)(?<!no\. )(?<!no\.)(?!(?:1[6-9]|20)\d{2}\b)(\d{1,4}), ?(?:pp?\. ?)?[a-z]?\d+\s?[-–]", rest)
         or re.search(r"(?<![\d–-])(?<!no\. )(\d{1,4}) ?\((?:1[6-9]|20)\d{2}\)", rest))
    if not m and not number and f["kind"] in ("article", "proceedings"):  # "Journal, 25."
        m = re.search(r"[^\W\d_].*, ?((?!(?:1[6-9]|20)\d{2}\b)\d{1,4})[.\s]*$", rest)
    if not m and not number and f["kind"] in ("article", "proceedings"):  # "Journal, 99, 2019.": 2019 may be a year or an article number, 99 is the volume
        m = re.search(r"[^\W\d_].*, ?((?!(?:1[6-9]|20)\d{2}\b)\d{1,4}), ?(?:1[6-9]|20)\d{2}[.\s]*$", rest)
    f["volume"] = m[1] if m else number["vol"] if number else None
    m = re.search(r"\b(?:no|issue|nomor)(?![a-z])\.?\s*(suppl(?:ement)?\.?\s?\w+|\w+)", rest, re.I) or re.search(r"\d\s?\(\s?((?!(?:19|20)\d{2}\)|pp?\.|hlm|hal)[\w\-–/ .]{1,12})\)", rest)
    f["issue"] = m[1].strip() if m else None
    m = (re.search(r"\b(?:pp?|hlm|hal)\.?\s*(?:art(?:icle)?\.?\s*(?:no\.?\s*)?)?([A-Za-z]?\d+(?:\s?[-–—]{1,2}\s?[A-Za-z]?\d+)?)", rest, re.I)
         or re.search(r"[:,]\s?([A-Za-z]?\d+\s?[-–—]{1,2}\s?[A-Za-z]?\d+)", rest)
         or re.search(r"\)\s?:\s?([A-Za-z]?\d+)", rest) or re.search(r"\d\(\w+\),\s([A-Za-z]?\d{2,})(?=\W|$)", rest))
    m = m or re.search(r"\d:\s?([A-Za-z]?\d+)(?=\W|$)", rest) or re.search(r"\d ?\((?:1[6-9]|20)\d{2}\) ([A-Za-z]?\d+(?:[-–]\d+)?)", rest)
    f["pages"] = (number["a"] or number["b"]) if number else re.sub(r"\s", "", m[1]) if m else None
    rest = printed
    c = re.split(r",?\s*\b(?:vol(?:ume)?\.?\s*(?:\d|,|$)|no\.\s*\d|pp?\.\s*\d|hlm\.|(?:1[6-9]|20)\d{2})|[.,;]?\s*\(?\d+\s?[(:,;]|\s\d+\b", rest, maxsplit=1, flags=re.I)[0]
    f["in_event"] = f["kind"] == "proceedings" or bool(re.match(r"\W*(?:in|dalam)[:\s]", rest, re.I))
    c = re.sub(r"^(?:in|dalam)[:\s]+", "", c.strip(" .,;:("), flags=re.I)
    f["container"] = c if 1 < len(c) < 200 and re.search(r"[^\W\d_]", c) else None
    m = re.search(r"\s*\(([^()]*\b(?:ed\.|edition|edisi|ed)[^()]*)\)\s*$", f["title"] or "", re.I)
    f["edition"] = m[1] if m else None
    if m:
        f["title"] = f["title"][:m.start()]
    if f["kind"] == "article" and re.match(r"^[A-Z][\w .]+:\s?[A-Z][\w &.]+$", rest.strip(" .")) and not f["volume"]:
        f["kind"] = "book"  # "City: Publisher"
    if f["kind"] == "article" and not (f["volume"] or f["pages"] or f["in_event"]) and _PUBLISHER.search(f["container"] or ""):
        f["kind"] = "book"
    if ieee and not f["edition"]:
        m = re.match(r"((?:\d+(?:st|nd|rd|th)|rev\.|revised|second|third|fourth|fifth) ed(?:ition|\.)?|edisi (?:ke-?\s?)?\w+|ed\.\s?\d+)[.,]?\s*", rest, re.I)
        if m:
            f["edition"], rest = m[1], rest[m.end():]
            f["kind"] = "book" if f["kind"] == "article" else f["kind"]
        if f["kind"] == "article" and not f["volume"] and not f["pages"] and re.search(r":\s?[^\W\d_a-z]", rest):
            f["kind"] = "book"
        if f["kind"] == "book":
            f["container"] = re.sub(r"^vol\. ?\w+[.,]\s*|,?\s*\(?(?:1[6-9]|20)\d{2}.*$", "", rest).strip(" .,;") or None
    f["publisher"] = None
    if f["kind"] == "book" and f["container"]:
        f["publisher"], f["container"] = f["container"], None
    for a in f["authors"]:
        if re.fullmatch(r"(?:[A-Z]\.[ -]?)*[A-Z]", a["given"]) and ("." in a["given"] or "." in head):
            a["given"] += "."
    for k in ("title", "year"):
        if not f[k]:
            f["parse_notes"].append(f"{k} not found")
    if not f["authors"]:
        f["parse_notes"].append("authors not found")
    return f


# -- lists --------------------------------------------------------------------
def split_references(block):
    lines = [ln.strip() for ln in block.replace("\r", "").split("\n")]
    lines = [re.sub(r"^[-*•]\s+", "", ln) for ln in lines]
    out = []
    if sum(bool(LABEL.match(ln)) for ln in lines) >= max(1, 0.3 * len([x for x in lines if x])):
        for ln in lines:
            if LABEL.match(ln):
                out.append(ln)
            elif ln and out:
                out[-1] += " " + ln
        return out
    if len(re.findall(r"\n\s*\n", block.strip())) >= 1:
        return [" ".join(p.split()) for p in re.split(r"\n\s*\n", "\n".join(lines).strip()) if p.strip()]
    for ln in filter(None, lines):
        done = out and re.search(r"(?:1[6-9]|20)\d{2}", out[-1]) and re.search(r"[.\d/a-z)]$", out[-1])
        if out and not (done and re.match(r"[^\W\d_a-z][\w'’\-]+(?:[ ,.]|$)", ln) and re.search(r"[.,(]", ln[:60])):
            out[-1] += " " + ln
        else:
            out.append(ln)
    return out


def _entry(i, raw, fields, label=None, key=None):
    return {"id": f"R{i}", "label": label, "key": key, "raw": raw, **fields}


def _bibtex(text):
    out, i = [], 0
    while (m := re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,").search(text, i)):
        depth, j = 1, m.end()
        while j < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[j], 0)
            j += 1
        i = j
        if m[1].lower() in ("comment", "string", "preamble"):
            continue
        body, f = text[m.end():j - 1], {}
        for k in re.finditer(r"(\w[\w\-]*)\s*=\s*", body):
            p = k.end()
            if p >= len(body) or body[:k.start()].count("{") != body[:k.start()].count("}"):
                continue
            if body[p] == "{":
                d, q = 1, p + 1
                while q < len(body) and d:
                    d += {"{": 1, "}": -1}.get(body[q], 0)
                    q += 1
                v = body[p + 1:q - 1]
            elif body[p] == '"':
                v = body[p + 1:body.find('"', p + 1)]
            else:
                v = re.match(r"[^,\n]*", body[p:])[0]
            f.setdefault(k[1].lower(), " ".join(v.split()))
        out.append((m[1].lower(), m[2], f, text[m.start():j]))
    return out


_TEX = {'"': "\u0308", "'": "\u0301", "`": "\u0300", "^": "\u0302", "~": "\u0303", "c": "\u0327", "v": "\u030c", "=": "\u0304"}


def _untex(s):
    s = re.sub(r"\\([\"'`^~=cv])\s*\{?\\?([A-Za-z])\}?", lambda m: unicodedata.normalize("NFC", m[2] + _TEX[m[1]]), s or "")
    return re.sub(r"[{}]", "", s.replace("\\&", "&").replace("\\o", "ø").replace("--", "–")).strip()


def _names(s):
    out = []
    for n in re.split(r"\s+and\s+", s or ""):
        if not n.strip() or n.strip() == "others":
            continue
        fam, _, giv = n.partition(",")
        if not giv:
            w = n.split()
            fam, giv = w[-1], " ".join(w[:-1])
        out.append({"family": _untex(fam), "given": _untex(giv)})
    return out


_BIBKIND = {"book": "book", "inbook": "book", "incollection": "book", "inproceedings": "proceedings", "conference": "proceedings",
            "phdthesis": "thesis", "mastersthesis": "thesis", "thesis": "thesis", "techreport": "report", "online": "webpage"}


def _structured(kind, authors, trunc, year, title, container, vol, iss, pages, doi, url, isbn, pmid=None, arxiv=None):
    y = re.search(r"\d{4}", str(year or ""))
    f = dict(authors=authors, authors_truncated=trunc, year=int(y[0]) if y else None, year_suffix="", title=title or None,
             container=container or None, volume=vol or None, issue=iss or None, pages=pages or None, doi=clean_doi(doi),
             url=url or None, arxiv=arxiv, pmid=pmid, isbn=re.sub(r"[^\dXx]", "", isbn or "") or None, kind=kind, parse_notes=[])
    f["structured"] = True
    return f


def from_bibtex(text):
    refs = []
    for typ, key, f, raw in _bibtex(text):
        g = lambda k: _untex(f.get(k, ""))
        eprint = f.get("eprint", "") if "arxiv" in (f.get("archiveprefix", "") + f.get("eprinttype", "")).lower() else ""
        m = re.search(r"arxiv\D{0,5}(\d{4}\.\d{4,5})", g("journal"), re.I)
        ax = eprint or (m[1] if m else None)
        refs.append(_entry(len(refs) + 1, raw, _structured(
            "preprint" if ax and not f.get("doi") else _BIBKIND.get(typ, "article"), _names(f.get("author") or f.get("editor")),
            "others" in f.get("author", ""), g("year") or g("date"), g("title"), g("journal") or g("journaltitle") or g("booktitle"),
            g("volume"), g("number"), g("pages") or g("eid"), f.get("doi"), f.get("url"), f.get("isbn"), arxiv=ax or None), key=key))
    return refs


def from_ris(text):
    refs, cur, raw = [], {}, []
    for ln in text.splitlines():
        m = re.match(r"^([A-Z][A-Z0-9])  -\s?(.*)$", ln)
        if not m:
            continue
        raw.append(ln)
        if m[1] != "ER":
            cur.setdefault(m[1], []).append(m[2].strip())
            continue
        g = lambda *ks: next((cur[k][0] for k in ks if cur.get(k)), "")
        kind = {"BOOK": "book", "CHAP": "book", "CONF": "proceedings", "CPAPER": "proceedings", "THES": "thesis", "RPRT": "report",
                "ELEC": "webpage", "UNPB": "preprint"}.get(g("TY"), "article")
        pages = "-".join(filter(None, (g("SP"), g("EP")))) if "-" not in g("SP") else g("SP")
        sn = g("SN")
        refs.append(_entry(len(refs) + 1, "\n".join(raw), _structured(
            kind, [n for a in cur.get("AU", cur.get("A1", [])) for n in _names(a)], False, g("PY", "Y1", "DA"), g("TI", "T1"),
            g("JO", "JF", "T2", "JA"), g("VL"), g("IS"), pages, g("DO"), g("UR"),
            sn if len(re.sub(r"[^\dXx]", "", sn)) in (10, 13) else ""), key=g("ID") or None))
        cur, raw = {}, []
    return refs


def from_csljson(text):
    refs = []
    kinds = {"book": "book", "chapter": "book", "paper-conference": "proceedings", "thesis": "thesis", "report": "report",
             "webpage": "webpage", "legislation": "regulation"}
    for it in json.loads(text):
        dp = ((it.get("issued") or {}).get("date-parts") or [[None]])[0]
        refs.append(_entry(len(refs) + 1, json.dumps(it, ensure_ascii=False), _structured(
            kinds.get(it.get("type"), "article"),
            [{"family": a.get("family") or a.get("literal") or "", "given": a.get("given") or ""} for a in it.get("author") or []],
            False, dp[0] if dp else None, it.get("title"), it.get("container-title"), str(it.get("volume") or ""),
            str(it.get("issue") or ""), it.get("page"), it.get("DOI"), it.get("URL"), it.get("ISBN")), key=str(it.get("id"))))
    return refs


def extract(path, as_list=False):
    """Return {"source","text","body","refs","ref_span","notes","warnings"}."""
    path = pathlib.Path(path)
    ext = path.suffix.lower()
    text, notes, fields = read_text(path)
    base = {"source": path.name, "text": text, "body": "", "ref_span": None, "notes": notes, "fields": fields,
            "warnings": injection_flags(text, path.name)}
    if ext in (".bib", ".ris") or ext == ".json":
        refs = {".bib": from_bibtex, ".ris": from_ris, ".json": from_csljson}[ext](text)
        return {**base, "refs": refs}
    heads = list(HEADING.finditer(text))
    if heads and not as_list:
        start = heads[-1].end()
        t = TAIL.search(text, start + 1)
        end = t.start() if t else len(text)
        base["body"], base["ref_span"] = text[:heads[-1].start()], [start, end]
        block = text[start:end]
    else:
        block = text
        base["ref_span"] = [0, len(text)]
        if not as_list:
            notes.append("No reference-list heading found: the whole input was read as a reference list.")
    refs = []
    for raw in split_references(block):
        if len(raw) < 8:
            continue
        m = LABEL.match(raw)
        label = next((g for g in m.groups() if g), None) if m else None
        refs.append(_entry(len(refs) + 1, raw, parse_reference(raw), label=label))
    return {**base, "refs": refs}
