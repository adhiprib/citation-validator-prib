"""Word output with the standard library only: a short report, and a copy of the manuscript with comments.

The copy is made by inserting comment marks into the original XML text. Nothing is parsed and written back, so every other
byte, including Zotero, Mendeley and EndNote fields, stays as it was."""
import re
import xml.etree.ElementTree as ET
import zipfile
from xml.parsers import expat
from xml.sax.saxutils import escape, quoteattr

from .extract import _docx
from .verify import open_fields, web_only
from .plain import FIELD, bucket, describe, problems, short

NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
COMMENTS = "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"
HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
AUTHOR = "Citation Validator PRIB"


class WordError(Exception):
    """The file cannot be annotated safely."""


def _x(s):
    """Text for XML, without characters that XML forbids."""
    return escape(re.sub("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "", str(s)))


# -- comments in a copy of the manuscript -------------------------------------------------
def _layout(xml):
    """Byte positions: for each w:r, in document order, (start, end, paragraph, generated).
    start and end enclose the paragraph child that has to be marked. generated: the run belongs to a bibliography that a
    reference manager writes, a field or box that holds whole paragraphs."""
    prefixes = re.findall(rb'xmlns:([\w.\-]+)=["\']' + NS.encode() + rb'["\']', xml)
    if not prefixes or len(set(prefixes)) > 1:
        raise WordError("unusual namespace prefixes in document.xml")
    w = prefixes[0].decode() + ":"
    stack, runs, paras, fields, open_ = [], [], [], [], []
    p = expat.ParserCreate()

    def start(name, attrs):
        at = p.CurrentByteIndex
        node = {"name": name, "start": at, "para": None, "child": None, "box": bool(stack and stack[-1]["box"]) or name == w + "txbxContent",
                "boxed": bool(stack and stack[-1]["boxed"]) or name == w + "sdt" and not (stack and stack[-1]["para"])}
        if name == w + "p":
            node["para"] = node
            paras.append(node)
        elif stack:
            up = stack[-1]
            node["para"] = up["para"]
            node["child"] = node if up is up["para"] else up["child"]
        stack.append(node)
        if name == w + "r":
            runs.append(node)
            node["fields"] = list(open_)
        elif name == w + "fldChar" and attrs.get(w + "fldCharType") == "begin":
            open_.append({"from": node["child"], "para": node["para"], "to": None})
        elif name == w + "fldChar" and attrs.get(w + "fldCharType") == "end" and open_:
            f = open_.pop()
            f["to"], f["end_para"] = node["child"], node["para"]
            fields.append(f)

    def end(name):
        node = stack.pop()
        node["end"] = xml.index(b">", p.CurrentByteIndex) + 1
    p.StartElementHandler, p.EndElementHandler = start, end
    p.Parse(xml, True)
    out = []
    for r in runs:
        if r["box"] or r["para"] is None or r["child"] is None:
            out.append(None)  # Word allows no comments inside text boxes
            continue
        a, b = r["child"], r["child"]
        for f in r["fields"]:  # outermost first: mark a whole citation field, never a part of it
            if f["to"] and f["para"] is f["end_para"] is r["para"]:
                a, b = f["from"], f["to"]
                break
        wide = any(f["to"] and f["para"] is not f["end_para"] for f in r["fields"])
        out.append((a["start"], b["end"], id(r["para"]), wide or r["boxed"]))
    return w[:-1], out


def _comment(w, i, date, paras):
    body = "".join(f'<{w}:p><{w}:r><{w}:t xml:space="preserve">{_x(t)}</{w}:t></{w}:r></{w}:p>' for t in paras)
    return f'<{w}:comment {w}:id="{i}" {w}:author={quoteattr(AUTHOR)} {w}:date="{date}" {w}:initials="CV">{body}</{w}:comment>'


def _span(runs, layout, start, end):
    """Union of the marked places for the text from start to end, inside the first paragraph that has any."""
    got = [layout[no] for a, b, no, _ in runs if a < end and b > start and no < len(layout) and layout[no]]
    got = [g for g in got if g[2] == got[0][2]]
    return (min(g[0] for g in got), max(g[1] for g in got), any(g[3] for g in got)) if got else None


def _instead(rid, start, audit, runs, layout):
    """Another place for an entry of a generated bibliography: its first citation, or else the text before the list.
    The reference manager would delete a comment inside the list, and LibreOffice shows it empty."""
    for c in audit["citations"]:
        if any(rid in it.get("ref_ids", []) for it in c["items"]):
            sp = _span(runs, layout, c["start"], c["end"])
            if sp:
                return sp
    before = [r for r in runs if r[1] <= start and r[2] < len(layout) and layout[r[2]] and not layout[r[2]][3]]
    return _span(runs, layout, before[-1][0], before[-1][1]) if before else None


def locate(refs, text, span):
    """Offsets of each raw entry in the document text; white space may differ."""
    a, b = span
    keep = [i for i in range(a, b) if not text[i].isspace()]
    flat, at, out = "".join(text[i] for i in keep), 0, {}
    for r in refs:
        raw = "".join(r["raw"].split())
        k = flat.find(raw, at)
        if k < 0:
            raw = raw[:60]
            k = flat.find(raw, at)
        if k >= 0 and raw:
            out[r["id"]] = (keep[k], keep[k + len(raw) - 1] + 1)
            at = k + len(raw)
    return out


def annotate(source, target, audit, doc, lang="id"):
    """Write a commented copy. Returns (comments written, places that could not be marked)."""
    with zipfile.ZipFile(source) as z:
        parts = [(i, z.read(i)) for i in z.infolist()]
    data = {i.filename: b for i, b in parts}
    xml = data["word/document.xml"]
    if not re.match(rb"\s*(?:\xef\xbb\xbf)?(?:<\?xml[^>]*?(?:encoding=[\"'](?i:utf-8)[\"'][^>]*)?\?>|<)", xml) or b"\x00" in xml[:200]:
        raise WordError("document.xml is not UTF-8")
    w, layout = _layout(xml)
    runs, pr = doc["fields"]["runs"], problems(audit, lang)
    where = {("ref", k): v for k, v in locate(doc["refs"], doc["text"], doc["ref_span"]).items()} if doc.get("ref_span") else {}
    where.update({("cite", c["id"]): (c["start"], c["end"]) for c in audit["citations"]})
    marks, lost = {}, 0
    for key, ps in [(("cite", k), v) for k, v in pr["cites"].items()] + [(("ref", k), v) for k, v in pr["refs"].items()]:
        if not ps:
            continue
        sp = _span(runs, layout, *where[key]) if key in where else None
        moved = bool(sp and sp[2] and key[0] == "ref")
        if moved:
            sp = _instead(key[1], where[key][0], audit, runs, layout)
        if not sp:
            lost += 1
            continue
        head = [L[lang]["entry"].format(name=pr["names"][key[1]])] if moved else []
        said = [] if moved else marks.setdefault(sp[:2], [])  # citations side by side may share a mark
        for p in ps:
            for t in (p["text"] + (f" {p['url']}" if p["url"] else ""), "→ " + p["advice"]):
                if t in said:
                    said.remove(t)  # one piece of advice for several differences, at the end
                said.append(t)
        if moved:
            marks.setdefault(sp[:2], []).extend(head + said)
    if not marks:
        return 0, lost

    name = "word/comments.xml"
    old = data.get(name)
    ids = [int(i) for i in re.findall(rb'<[\w.\-]+:comment\b[^>]*?\s[\w.\-]+:id="(\d+)"', old or b"")]
    ids += [int(i) for i in re.findall(rb'<[\w.\-]+:comment(?:RangeStart|RangeEnd|Reference)\b[^>]*?:id="(\d+)"', xml)]
    n = max(ids, default=-1) + 1
    made, inserts = [], []
    for k, (sp, said) in enumerate(sorted(marks.items())):
        i = n + k
        made.append((i, said))
        inserts.append((sp[0], 1, k, f'<{w}:commentRangeStart {w}:id="{i}"/>'))
        inserts.append((sp[1], 0, k, f'<{w}:commentRangeEnd {w}:id="{i}"/><{w}:r><{w}:commentReference {w}:id="{i}"/></{w}:r>'))
    out, at = [], 0
    for pos, _, _, s in sorted(inserts):
        out += [xml[at:pos], s.encode()]
        at = pos
    data["word/document.xml"] = b"".join(out + [xml[at:]])

    if old:
        cw = re.search(rb'xmlns:([\w.\-]+)=["\']' + NS.encode(), old)
        close = max(old.rfind(b"</" + cw[1] + b":comments>"), -1) if cw else -1
        if close < 0:
            raise WordError("the existing comments could not be extended")
        data[name] = old[:close] + "".join(_comment(cw[1].decode(), i, audit["created"], s) for i, s in made).encode() + old[close:]
    else:
        data[name] = (HEAD + f'<w:comments xmlns:w="{NS}">' + "".join(_comment("w", i, audit["created"], s) for i, s in made) + "</w:comments>").encode()
        rels = data.get("word/_rels/document.xml.rels") or (HEAD + f'<Relationships xmlns="{PKG}"></Relationships>').encode()
        rid = "rIdCitationValidator"
        while re.search(rb"""\bId\s*=\s*["']""" + rid.encode() + rb"""["']""", rels):
            rid += "x"
        data["word/_rels/document.xml.rels"] = _append(rels, "Relationships", f'<Relationship Id="{rid}" Type="{REL}/comments" Target="comments.xml"/>')
        data["[Content_Types].xml"] = _append(data["[Content_Types].xml"], "Types", f'<Override PartName="/{name}" ContentType="{COMMENTS}"/>')

    for part in ("word/document.xml", name, "word/_rels/document.xml.rels", "[Content_Types].xml"):
        ET.fromstring(data[part])  # still well-formed
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for i, _ in parts:
            z.writestr(i, data.pop(i.filename), compress_type=i.compress_type)
        for k, b in data.items():
            z.writestr(k, b)
    text, _, fields = _docx(target)
    if text != doc["text"] or fields["live"] != doc["fields"]["live"] or fields["managers"] != doc["fields"]["managers"]:
        raise WordError("the copy does not read the same as the original")
    return len(made), lost


def _append(xml, tag, new):
    """Insert an element before the closing tag, in the prefix that the part uses."""
    m = re.search(rb"</((?:[\w.\-]+:)?)" + tag.encode() + rb">\s*$", xml)
    if not m:  # an empty list written as <Relationships .../>
        m = re.search(rb"<((?:[\w.\-]+:)?)" + tag.encode() + rb"\b([^>]*)/>\s*$", xml)
        if not m:
            raise WordError(f"unexpected end of {tag}")
        return xml[:m.start()] + b"<" + m[1] + tag.encode() + m[2] + b">" + new.replace("<", "<" + m[1].decode(), 1).encode() + b"</" + m[1] + tag.encode() + b">"
    return xml[:m.start()] + new.replace("<", "<" + m[1].decode(), 1).encode() + xml[m.start():]


# -- report ---------------------------------------------------------------------------------
L = {
    "id": dict(entry="Entri {name} di daftar pustaka:", title="Laporan pemeriksaan referensi", file="Naskah", date="Tanggal periksa", once="Tiap referensi dihitung sekali, menurut tindakan utamanya. Satu referensi bisa punya temuan lain di bawah ini.", fix="Perlu diperbaiki", check="Perlu dicek", fine="Cocok dengan sumber", refs="referensi diperiksa",
               sums="Ringkasan masalah", none="Tidak ada masalah yang ditemukan.", no="No.", ref="Referensi", what="Temuan dan saran", text="Sitasi di teks", place="Sitasi", near="Potongan kalimat", entries="Daftar pustaka",
               src="Buka sumber", gaps="Sebagian isian tidak bisa dipastikan dari catatan sumber, jadi cek sendiri isian ini: ", unread="Sebagian isian tidak terbaca di entri, padahal ada di sumber, jadi tidak ikut diperiksa: ", web="Buktinya hanya halaman web, jadi buka sekali dan pastikan itu halaman karyanya: ", general="Catatan umum", para="paragraf", places="{n} tempat",
               limit="“Cocok dengan sumber” berarti karyanya ada dan data yang dibandingkan sama. Laporan ini tidak menilai isi atau mutu karya, dan “tidak ditemukan” tidak berarti karangan. "
                     "Rincian dan bukti tiap temuan bisa diminta kepada yang menjalankan pemeriksaan ini."),
    "en": dict(entry="Entry {name} in the reference list:", title="Reference check report", file="Manuscript", date="Date checked", once="Each reference is counted once, by its main action. It may have other findings below.", fix="To correct", check="To check", fine="Agrees with the source", refs="references checked",
               sums="Summary of problems", none="No problems were found.", no="No.", ref="Reference", what="Findings and advice", text="Citations in the text", place="Citation", near="Passage", entries="Reference list",
               src="Open the source", gaps="The source's record does not confirm some details, so check these yourself: ", unread="Some details could not be read in the entry although the source has them, so they were not checked: ", web="The only evidence is a web page, so open it once and make sure that it is the page of the work: ", general="General notes", para="paragraph", places="{n} places",
               limit="“Agrees with the source” means that the work exists and the compared details are the same. This report does not rate content or quality, and “not found” does not mean invented. "
                     "Ask the person who ran this check for the details and the evidence."),
}
COLOUR = {"fix": ("9C2A1E", "FBE9E7"), "check": ("8A5A00", "FFF4DC"), "fine": ("1F6B3A", "E6F4EA")}


class _Doc:
    def __init__(self):
        self.body, self.links = [], []

    def run(self, t, b=False, color=None, size=None, link=None):
        pr = ("<w:b/>" if b else "") + (f'<w:color w:val="{color or "0B57D0"}"/>' if color or link else "") + (f'<w:sz w:val="{size}"/>' if size else "") + ('<w:u w:val="single"/>' if link else "")
        pr = f"<w:rPr>{pr}</w:rPr>" if pr else ""
        r = f'<w:r>{pr}<w:t xml:space="preserve">{_x(t)}</w:t></w:r>'
        if link:
            self.links.append(link)
            r = f'<w:hyperlink r:id="rL{len(self.links)}">{r}</w:hyperlink>'
        return r

    def p(self, *runs, style=None, after=80, keep=False, align=None):
        pr = (f'<w:pStyle w:val="{style}"/>' if style else "") + ("<w:keepNext/>" if keep else "") + ("" if style else f'<w:spacing w:before="0" w:after="{after}"/>') \
            + (f'<w:jc w:val="{align}"/>' if align else "")
        return f"<w:p><w:pPr>{pr}</w:pPr>{''.join(runs)}</w:p>"

    def table(self, widths, rows, head=None, fills=None):
        def cell(k, inner, fill):
            shade = f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else ""
            return f'<w:tc><w:tcPr><w:tcW w:w="{widths[k]}" w:type="dxa"/>{shade}</w:tcPr>{inner}</w:tc>'
        o = ['<w:tbl><w:tblPr><w:tblW w:w="%d" w:type="dxa"/><w:tblInd w:w="0" w:type="dxa"/><w:tblBorders>%s</w:tblBorders><w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="70" w:type="dxa"/><w:left w:w="100" w:type="dxa"/>'
             '<w:bottom w:w="40" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>%s</w:tblGrid>'
             % (sum(widths), "".join(f'<w:{e} w:val="single" w:sz="4" w:space="0" w:color="C9CDD2"/>' for e in ("top", "left", "bottom", "right", "insideH", "insideV")),
                "".join(f'<w:gridCol w:w="{x}"/>' for x in widths))]
        if head:
            o.append("<w:tr><w:trPr><w:cantSplit/><w:tblHeader/></w:trPr>" + "".join(cell(k, self.p(self.run(h, b=True)), "EEF1F4") for k, h in enumerate(head)) + "</w:tr>")
        for row in rows:
            o.append("<w:tr><w:trPr><w:cantSplit/></w:trPr>" + "".join(cell(k, c, fills[k] if fills else None) for k, c in enumerate(row)) + "</w:tr>")
        return "".join(o) + "</w:tbl>"


def _said(d, ps, t):
    """Findings, then each piece of advice once."""
    o, tips = [], []
    for p in ps:
        o.append(d.p(d.run(p["text"]), *([d.run(" "), d.run(t["src"], link=p["url"])] if p["url"] else []), after=40))
        if p["advice"] not in tips:
            tips.append(p["advice"])
    return "".join(o) + d.p(d.run(" ".join(tips), color="555F6B"), after=40)


def write_report(path, audit, lang="id"):
    """One page that says what to do, then the details. Returns {"fix", "check", "fine"} counts of references."""
    t, d, pr, res = L[lang], _Doc(), problems(audit, lang), audit["results"]
    b, names = d.body, pr["names"]
    group = {x["id"]: bucket(pr["refs"][x["id"]]) for x in res}
    n = {k: sum(v == k for v in group.values()) for k in ("fix", "check", "fine")}
    b.append(d.p(d.run(t["title"]), style="Title"))
    b.append(d.p(d.run(f"{t['file']}: {audit['source']}"), after=20))
    b.append(d.p(d.run(f"{t['date']}: {audit['created'][:10]}  |  {len(res)} {t['refs']}"), after=160))
    b.append(d.table([3090] * 3, [[d.p(d.run(n[k], b=True, color=COLOUR[k][0], size=40), after=0, align="center") + d.p(d.run(t[k], color=COLOUR[k][0]), align="center") for k in n]],
                     fills=[COLOUR[k][1] for k in n]))
    b.append(d.p(d.run(t["once"], color="555F6B", size=18), after=60))
    b.append(d.p(d.run(t["sums"]), style="Heading1"))
    by_cite = {c["id"]: c for c in audit["citations"]}
    kinds = {}
    for rid, ps in pr["refs"].items():
        for p in ps:
            kinds.setdefault((p["bucket"], p["head"]), {})[names[rid]] = 1
    for cid, ps in pr["cites"].items():
        for p in ps:
            if p["head"]:
                k = kinds.setdefault((p["bucket"], p["head"]), {})
                tag = by_cite[cid]["text"].strip("^")
                k[tag] = k.get(tag, 0) + 1
    for g in ("fix", "check"):
        rows = [(h, w) for (k, h), w in kinds.items() if k == g] + [(p["head"], {}) for p in pr["general"] if p["bucket"] == g]
        if rows:
            b.append(d.p(d.run(t[g], b=True, color=COLOUR[g][0]), after=40, keep=True))
        for h, w in rows:
            shown = [k + (f" ({t['places'].format(n=v)})" if v > 1 else "") for k, v in list(w.items())[:14]]
            b.append(d.p(d.run(h, b=True), d.run((": " + ", ".join(shown) + (f", +{len(w) - 14}" if len(w) > 14 else "")) if w else ""), style="ListBullet"))
    if not kinds and not pr["general"]:
        b.append(d.p(d.run(t["none"])))
    fine = [names[i] for i, g in group.items() if g == "fine"]
    if fine:
        b.append(d.p(d.run(t["fine"] + ": ", b=True, color=COLOUR["fine"][0]), d.run(", ".join(fine))))
    b.append(d.p(d.run(t["limit"], color="555F6B", size=18), after=120))
    details = any(pr["refs"].values()) or pr["cites"] or pr["general"]
    if details:
        b.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
    for g in ("fix", "check"):
        rows = []
        for x in res:
            if group[x["id"]] == g:
                rows.append([d.p(d.run(names[x["id"]], b=True)), d.p(d.run(short(describe(x), 220))), _said(d, pr["refs"][x["id"]], t)])
        if rows:
            b.append(d.p(d.run(f"{t[g]}: {t['entries'].lower()}"), style="Heading1"))
            b.append(d.table([800, 3370, 5100], rows, [t["no"], t["ref"], t["what"]]))
    rows = [[d.p(d.run(by_cite[c]["text"].strip("^"), b=True), after=0) + d.p(d.run(f"{t['para']} {by_cite[c]['location']['paragraph']}", color="555F6B", size=17)),
             d.p(d.run("…" + short(by_cite[c]["context"].partition(" ")[2] or by_cite[c]["context"], 200))), _said(d, ps, t)]
            for c, ps in sorted(pr["cites"].items(), key=lambda q: by_cite[q[0]]["start"])]
    if rows:
        b.append(d.p(d.run(t["text"]), style="Heading1"))
        b.append(d.table([1500, 3170, 4600], rows, [t["place"], t["near"], t["what"]]))
    if pr["general"]:
        b.append(d.p(d.run(t["general"]), style="Heading1"))
        b += [_said(d, [p], t) for p in pr["general"]]
    label = lambda u: FIELD[lang][u].lower() if u != "doi" else "DOI"
    for key, k in (("gaps", "unchecked"), ("unread", "unread")):
        left = lambda x: [f for f in open_fields(x, k) if f not in ("container", "bracket_title")]  # those two are listed as findings
        gaps = [f"{names[x['id']]} ({', '.join(map(label, left(x)))})" for x in res if left(x)]
        if gaps:
            b.append(d.p(d.run(t[key] + "; ".join(gaps) + ".", color="555F6B", size=18)))
    web = [x for x in res if web_only(x)]
    if web:
        runs = [d.run(t["web"], color="555F6B", size=18)]
        for x in web:
            runs += [d.run(names[x["id"]] + " ", color="555F6B", size=18), d.run(t["src"], size=18, link=x["evidence"][0]["url"]), d.run("; " if x is not web[-1] else ".", color="555F6B", size=18)]
        b.append(d.p(*runs))
    _pack(path, d, t["title"])
    return n


def _pack(path, d, title):
    def style(i, name, ppr, rpr):
        return (f'<w:style w:type="paragraph" w:styleId="{i}"><w:name w:val="{name}"/><w:basedOn w:val="Normal"/><w:qFormat/>'
                f"<w:pPr>{ppr}</w:pPr><w:rPr>{rpr}</w:rPr></w:style>")
    styles = (f'<w:styles xmlns:w="{NS}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri" w:eastAsia="Calibri"/><w:sz w:val="21"/><w:szCs w:val="21"/></w:rPr></w:rPrDefault>'
              '<w:pPrDefault/></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
              + style("Title", "Title", '<w:spacing w:before="0" w:after="100"/>', '<w:b/><w:color w:val="1F2933"/><w:sz w:val="36"/>')
              + style("Heading1", "heading 1", '<w:keepNext/><w:spacing w:before="260" w:after="100"/><w:outlineLvl w:val="0"/>', '<w:b/><w:color w:val="1F2933"/><w:sz w:val="26"/>')
              + style("ListBullet", "List Bullet", '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr><w:spacing w:before="0" w:after="50"/><w:ind w:left="360" w:hanging="260"/>', "") + "</w:styles>")
    numbering = (f'<w:numbering xmlns:w="{NS}"><w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/>'
                 '<w:pPr><w:ind w:left="360" w:hanging="260"/></w:pPr></w:lvl></w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
    footer = (f'<w:ftr xmlns:w="{NS}"><w:p><w:pPr><w:jc w:val="right"/></w:pPr><w:r><w:rPr><w:color w:val="555F6B"/><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">citation-validator-prib  |  </w:t></w:r>'
              '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>')
    sect = '<w:sectPr><w:footerReference w:type="default" r:id="rF"/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1200" w:right="1318" w:bottom="1100" w:left="1318" w:header="600" w:footer="600" w:gutter="0"/></w:sectPr>'
    body = "".join(d.body)
    main = "application/vnd.openxmlformats-officedocument.wordprocessingml."
    files = {
        "[Content_Types].xml": f'<Types xmlns="{CT}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                               f'<Override PartName="/word/document.xml" ContentType="{main}document.main+xml"/><Override PartName="/word/styles.xml" ContentType="{main}styles+xml"/>'
                               f'<Override PartName="/word/numbering.xml" ContentType="{main}numbering+xml"/><Override PartName="/word/footer1.xml" ContentType="{main}footer+xml"/>'
                               '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>',
        "_rels/.rels": f'<Relationships xmlns="{PKG}"><Relationship Id="rId1" Type="{REL}/officeDocument" Target="word/document.xml"/>'
                       '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>',
        "docProps/core.xml": f'<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>{_x(title)}</dc:title>'
                             f'<dc:creator>{AUTHOR}</dc:creator></cp:coreProperties>',
        "word/document.xml": f'<w:document xmlns:w="{NS}" xmlns:r="{REL}"><w:body>{body}{sect}</w:body></w:document>',
        "word/styles.xml": styles, "word/numbering.xml": numbering, "word/footer1.xml": footer,
        "word/_rels/document.xml.rels": f'<Relationships xmlns="{PKG}"><Relationship Id="rS" Type="{REL}/styles" Target="styles.xml"/><Relationship Id="rN" Type="{REL}/numbering" Target="numbering.xml"/>'
                                        f'<Relationship Id="rF" Type="{REL}/footer" Target="footer1.xml"/>'
                                        + "".join(f'<Relationship Id="rL{i}" Type="{REL}/hyperlink" Target={quoteattr(u)} TargetMode="External"/>' for i, u in enumerate(d.links, 1)) + "</Relationships>",
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in files.items():
            ET.fromstring(v)
            z.writestr(k, HEAD + v)
