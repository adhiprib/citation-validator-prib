"""In-text citations: extraction and matching with the reference list."""
import re

from .common import name_tokens, norm, norm_title, same_person, similarity

_N = r"\d{1,3}"
_LIST = rf"{_N}(?:\s*[,;–—-]\s*{_N})*"
_LOC = r"(?:,\s*(?P<loc>(?:pp?|hlm|hal|sec|ch|bab|fig|gambar|tabel|table|eq)\.?\s*[\w.–-]+))?"
BRACKET = re.compile(rf"\[(?P<n>{_LIST}){_LOC}\](?:\s?(?P<sep>[–—-])\s?\[(?P<n2>{_N})\])?")
PAREN = re.compile(rf"(?<![\w\]])\((?P<n>{_LIST}){_LOC}\)")
CARET = re.compile(rf"(?:\^|<sup>)\s?(?P<n>{_LIST})\s?(?:\((?P<loc>(?:pp?|hlm|hal)\.?\s*[\w.–-]+)\))?(?:\^|</sup>)")
_SUPS = "⁰¹²³⁴⁵⁶⁷⁸⁹"
USUP = re.compile(rf"(?<=[A-Za-z.,;:)”\"])(?P<n>[{_SUPS}]+(?:[˒,⁻–-][{_SUPS}]+)*)")
_CH = r"[\w'’\-\u0300-\u036f]"  # letters may be stored with separate accents
_NAME = rf"(?:(?:van|von|de|der|den|di|da|la|le|el|al|bin)[ -])*[^\W\d_a-z]{_CH}+(?: [^\W\d_a-z]{_CH}+){{0,2}}"
_ETAL = r"(?:,? (?:et\.? al|dkk|and others|dan kawan-kawan)\.?,?)"
_YEAR = r"(?:1[6-9]|20)\d{2}[a-z]?"
_WHO = rf"{_NAME}(?:{_ETAL}|(?:, {_NAME})*,? (?:&|and|dan) {_NAME})?"
NARR = re.compile(rf"(?P<who>{_WHO})(?:'s|’s)? \((?P<yrs>{_YEAR}(?:, {_YEAR})*)(?:, (?P<loc>[^()]{{2,25}}))?\)")
GROUP = re.compile(r"\((?P<g>[^()]*\b(?:1[6-9]|20)\d{2}[a-z]?[^()]*)\)")
ITEM = re.compile(rf"^(?P<pre>(?:[a-z][\w.,]* ){{0,4}})(?P<who>{_WHO}),? (?P<yrs>{_YEAR}(?:, ?(?:{_YEAR}|[a-z]\b))*)(?:[,:] ?(?P<loc>.{{1,30}}))?$")
_NOTNAME = {norm(w) for w in "January February March April May June July August September October November December Januari Februari Maret "
            "Mei Juni Juli Agustus Oktober Desember Table Tabel Figure Fig Gambar Equation Persamaan Eq Tahun Year In Pada".split()}
_NOTCITE = re.compile(r"(?:eq|eqs|equation|equations|persamaan|pers|fig|figure|gambar|tabel|table|step|langkah|section|bagian)\.?\s*$", re.I)


def expand(spec):
    """'1,3-5' -> [1,3,4,5]"""
    out = []
    for part in re.split(r"[,;˒]", spec):
        ab = [int(x) for x in re.split(r"[–—\-⁻]", part.strip()) if x.strip()]
        if len(ab) == 2 and ab[0] <= ab[1] <= ab[0] + 200:
            out += range(ab[0], ab[1] + 1)
        else:
            out += ab
    return out


_SET_WORD = re.compile(r"(?:[=∈]|\b(?:himpunan(?: fuzzy)?|(?:fuzzy )?sets?|domain|membership function|(?:fungsi )?keanggotaan):?)\s*$", re.I)
_RANGE_WORD = re.compile(r"\b(?:range|interval|rentang|selang)(?: (?:of|dari|antara|between))?:?\s*$", re.I)


def _is_value_set(spec, nums, before):
    """Numbers in brackets that are data, such as the fuzzy set [0, 0,5, 1] or x = [1, 5]."""
    if 0 in nums:
        return True
    if len(nums) > 1 and _SET_WORD.search(before) or len(nums) == 2 and _RANGE_WORD.search(before):
        return True
    # Decimal commas mix "1,5" with ", ". A citation list that does so still never repeats or goes back.
    mixed = re.search(r"\d,\d", spec) and re.search(r"\d\s*,\s+\d|\d\s+,|;", spec)
    return bool(mixed) and any(a >= b for a, b in zip(nums, nums[1:]))


def _numeric(body, rx, form, limit):
    out = []
    for m in rx.finditer(body):
        spec = m["n"]
        if form == "superscript" and spec[0] in _SUPS:
            spec = "".join(str(_SUPS.index(c)) if c in _SUPS else c for c in spec)
            word = re.search(r"([A-Za-z]+)$", body[:m.start()])
            if word and (len(word[1]) <= 3 or word[1] in ("watt", "volt")):
                continue  # units: m², cm³
        if m.groupdict().get("n2"):
            spec += "-" + m["n2"]
        nums = expand(spec)
        if _is_value_set(spec, nums, body[max(0, m.start() - 40):m.start()]):
            continue
        if form == "paren" and (_NOTCITE.search(body[max(0, m.start() - 14):m.start()]) or max(nums) > limit
                                or re.search(r"(?:^|\n|\s{3,})\s*$", body[:m.start()]) or re.match(r"\s*(?:\n|$)", body[m.end():])):
            continue
        out.append({"start": m.start(), "end": m.end(), "text": m[0], "system": "numeric", "form": form,
                    "items": [{"number": n, "locator": None} for n in nums]})
        if m.groupdict().get("loc"):
            out[-1]["items"][-1]["locator"] = m["loc"]
    return out


def _who(text):
    etal = bool(re.search(_ETAL + r"\s*$", text))
    text = re.sub(_ETAL + r"\s*$", "", text)
    return [w.strip() for w in re.split(r",? (?:&|and|dan) |, ", text) if w.strip()], etal


def _author_year(body):
    out = []
    for m in NARR.finditer(body):
        who = m["who"]
        first = who.split()[0]
        if norm(first) in _NOTNAME or (norm(first) in ("menurut", "according", "the") and len(who.split()) > 1):
            if norm(first) in _NOTNAME and len(who.split()) == 1:
                continue
            who = who.split(" ", 1)[1] if " " in who else who
        names, etal = _who(who)
        start = m.start() + m["who"].rfind(who)
        out.append({"start": start, "end": m.end(), "text": body[start:m.end()], "system": "author-year", "form": "narrative",
                    "items": [{"names": names, "etal": etal, "year": int(y[:4]), "suffix": y[4:], "locator": m["loc"], "prefix": ""}
                              for y in re.split(r", ?", m["yrs"])]})
    taken = [(c["start"], c["end"]) for c in out]
    for m in GROUP.finditer(body):
        if any(a <= m.start() < b for a, b in taken):
            continue
        items = []
        for part in m["g"].split(";"):
            im = ITEM.match(part.strip())
            if not im or norm(im["who"].split()[0]) in _NOTNAME:
                items = None
                break
            names, etal = _who(im["who"])
            base = None
            ys = re.split(r", ?", im["yrs"])
            for k, y in enumerate(ys):
                base, suf = (int(y[:4]), y[4:]) if len(y) >= 4 else (base, y)
                items.append({"names": names, "etal": etal, "year": base, "suffix": suf, "prefix": im["pre"].strip() if not k else "",
                              "locator": im["loc"] if k == len(ys) - 1 else None})
        if items:
            out.append({"start": m.start(), "end": m.end(), "text": m[0], "system": "author-year", "form": "parenthetical", "items": items})
    return out


def find_citations(body, n_refs=0, numbered=True):
    br = _numeric(body, BRACKET, "bracket", n_refs)
    sup = _numeric(body, CARET, "superscript", n_refs) + _numeric(body, USUP, "superscript", n_refs)
    ay = _author_year(body)
    par = _numeric(body, PAREN, "paren", n_refs) if numbered and not br and not sup else []
    out = sorted(br + sup + par + ay, key=lambda c: c["start"])
    for i, c in enumerate(out, 1):
        c["id"] = f"C{i}"
        c["location"] = {"paragraph": body[:c["start"]].count("\n") + 1, "offset": c["start"]}
        c["context"] = " ".join(body[max(0, c["start"] - 90):c["end"] + 20].split())
    return out


def _fam(a):
    return norm(a.get("family") or a.get("given") or "")


def _name_hit(cited, author):
    c, f = norm(cited), _fam(author)
    return bool(c and f) and (c == f or c in f.split() or f in c.split() or c.split()[-1] == f.split()[-1])


def candidates(item, refs):
    if "number" in item:
        by_label = [r for r in refs if r.get("label") and int(r["label"]) == item["number"]]
        if by_label or any(r.get("label") for r in refs):
            return by_label
        return [refs[item["number"] - 1]] if 0 < item["number"] <= len(refs) else []
    hits = []
    for r in refs:
        a = r.get("authors") or []
        if not a or r.get("year") != item["year"] or not _name_hit(item["names"][0], a[0]):
            continue
        if item["suffix"] and (r.get("year_suffix") or "") != item["suffix"]:
            continue
        rest = item["names"][1:]
        if rest and not all(any(_name_hit(n, x) for x in a[1:]) for n in rest):
            continue
        hits.append(r)
    if len(hits) > 1:  # the number of cited names can separate same-author works
        n = len(item["names"])
        narrow = [r for r in hits if (len(r["authors"]) > 2 if item["etal"] else len(r["authors"]) == n)]
        hits = narrow or hits
    return hits


def link(cites, refs):
    """Attach ref ids; report orphans, uncited entries, ambiguity and duplicates."""
    used, issues = set(), []
    for c in cites:
        for it in c["items"]:
            hit = candidates(it, refs)
            it["ref_ids"] = [r["id"] for r in hit]
            tag = f"[{it['number']}]" if "number" in it else f"{', '.join(it['names'])}{' et al.' if it['etal'] else ''} {it['year']}{it['suffix']}"
            if not hit:
                near = [] if "number" in it else [r["id"] for r in refs if r.get("authors") and _name_hit(it["names"][0], r["authors"][0])]
                issues.append({"type": "ORPHAN_CITATION", "citation": c["id"], "tag": tag, "others": near, "detail": f"{tag} has no entry in the reference list"
                               + (f"; same first author but another year: {', '.join(near)}" if near else "")})
            elif len(hit) > 1:
                issues.append({"type": "AMBIGUOUS_CITATION", "citation": c["id"], "tag": tag, "others": it["ref_ids"], "detail": f"{tag} fits {', '.join(it['ref_ids'])}"})
            used.update(it["ref_ids"])
    if cites:
        issues += [{"type": "UNCITED_REFERENCE", "ref": r["id"], "detail": "in the list but never cited in the text"}
                   for r in refs if r["id"] not in used]
    return issues + not_authors(refs) + duplicates(refs)


def _first(ref):
    a = ref["authors"][0]
    return " ".join(filter(None, (a.get("given"), a.get("family"))))


def _other_people(a, b):
    return bool(a.get("authors") and b.get("authors")) and same_person(a["authors"][0], b["authors"][0]) == "no"


# A name with "et al." is a researcher. A bare name or a pair may be a product or a term, so it needs more proof.
_MENTION = re.compile(rf"(?P<strong>{_NAME}(?={_ETAL}))(?P<etal>{_ETAL})|(?P<weak>{_NAME}(?:,? (?:&|and|dan) {_NAME})?)(?= ?(?:\((?:1[6-9]|20)\d{{2}}[a-z]?\) ?)?[\[(^<])")
_LEAD = {norm(w) for w in "Menurut Oleh Penelitian Studi Hasil Kajian Karya Metode Pada Dalam Dari Sementara Selanjutnya Kemudian Sedangkan Namun "
         "Berdasarkan Seperti According By In The Study Work Research Later However While As From And Dan".split()}
_BY = re.compile(r"\b(?:menurut|oleh|penelitian|studi|according to|by|work of|study of)\s*$", re.I)
_DID = re.compile(r"\s*(?:juga |telah |sudah |have |has |also )?(?:meneliti|menyatakan|menunjukkan|melaporkan|menemukan|menyimpulkan|menjelaskan|melakukan|menyelidiki|mengkaji|menganalisis|mengusulkan|mengembangkan|membandingkan|menguji|"
                  r"studied|reported|showed|found|stated|concluded|investigated|proposed|examined|compared|analy[sz]ed|measured|developed|observed|explained)\b", re.I)
_JOIN = re.compile(r"\s*[,;]?\s*(?:serta|dan|and|&|juga)?\s*", re.I)
_SENTENCE_END = re.compile(r"\n|[.!?][\])\"”’]*\s+(?=[A-Z])")


def _mentioned(text):
    names = []
    for w in re.split(r",? (?:&|and|dan) ", text):
        w = w.split()
        while len(w) > 1 and norm(w[0]) in _LEAD:
            w = w[1:]
        if w and norm(w[0]) not in _LEAD | _NOTNAME:
            names.append(" ".join(w))
    return names


def _is_author(name, ref):
    toks = {t for t in norm(name).split() if len(t) > 1}
    return any(toks & name_tokens(a) for a in ref.get("authors") or [])


def _beside_authors(body, mentions, k, nums, refs):
    """'A and B [1] serta C and D [2]': the pair stands beside another pair, and that one consists of authors in the list."""
    def after(m):
        end = m.end()
        for c in nums:
            if c["start"] >= end and _JOIN.fullmatch(body[end:c["start"]]):
                end = c["end"]
        return end

    def people(m):
        names = _mentioned(m["strong"] or m["weak"])
        return len(names) == 2 and all(any(_is_author(n, r) for r in refs) for n in names)
    m = mentions[k]
    prev, nxt = mentions[k - 1] if k else None, mentions[k + 1] if k + 1 < len(mentions) else None
    joined = lambda a, b: "\n" not in body[after(a):b.start()] and _JOIN.fullmatch(body[after(a):b.start()])
    return bool(prev and joined(prev, m) and people(prev) or nxt and joined(m, nxt) and people(nxt))


def name_mismatches(body, cites, refs):
    """'Bezza et al. [9]' while entry 9 is by other people. The next number in the same sentence belongs to the name."""
    out, by_id = [], {r["id"]: r for r in refs}
    nums = [c for c in cites if c["system"] == "numeric"]
    mentions = list(_MENTION.finditer(body)) if nums else []
    for k, m in enumerate(mentions):
        strong = bool(m["strong"])
        names = _mentioned(m["strong"] or m["weak"])
        c = next((c for c in nums if c["start"] >= m.end()), None)
        if not c or not names:
            continue
        gap = body[m.end():c["start"]]
        near = re.fullmatch(r"\s*(?:\((?:1[6-9]|20)\d{2}[a-z]?\))?\s*", gap) is not None
        if not near and (not strong or len(gap) > 250 or _SENTENCE_END.search(gap)
                         or any(n["strong"] and n.end() <= c["start"] for n in mentions[k + 1:])):
            continue
        group = [c]  # "[1], [2]" is one cluster
        for d in nums[nums.index(c) + 1:]:
            if not re.fullmatch(r"\s*[,;–-]?\s*(?:and|dan|&)?\s*", body[group[-1]["end"]:d["start"]]):
                break
            group.append(d)
        entries = [by_id[i] for d in group for it in d["items"] for i in it.get("ref_ids", [])]
        if not entries or not all(r.get("authors") for r in entries) or any(_is_author(n, r) for n in names for r in entries):
            continue
        # "In [5], Bezza et al. ... better than [9]": the number before the name already explains it.
        start = max([0] + [e.end() for e in _SENTENCE_END.finditer(body, 0, m.start())])
        if any(_is_author(n, by_id[i]) for p in nums if start <= p["start"] < m.start() for it in p["items"] for i in it.get("ref_ids", []) for n in names):
            continue
        owner = [r for r in refs if any(_is_author(n, r) for n in names)]
        # A pair that is in no entry may be an equation or a method ("Dittus and Boelter [5]"). It counts as people only
        # after a word such as "menurut", with a year, before a verb that only people do, or beside a pair of known authors.
        before = body[max(0, m.start() - 30):m.start()]  # the lead word itself may have been read as part of the name
        said = _BY.search(before) or _BY.search(before + (m["weak"] or "").split(" ")[0])
        pair = not strong and len(names) == 2 and (said or re.search(r"\((?:1[6-9]|20)\d{2}[a-z]?\)", gap) or _DID.match(body, group[-1]["end"]) or _beside_authors(body, mentions, k, nums, refs))
        if not strong and not owner and not pair:
            continue
        who = " and ".join(names) + (" et al." if strong else "")
        what = "; ".join(f"{r['id']} is by {_first(r)}" + (" et al." if len(r["authors"]) > 1 or r.get("authors_truncated") else "") for r in entries[:4])
        out.append({"type": "NAME_NUMBER_MISMATCH", "citation": c["id"], "tag": c["text"], "who": who, "names": names, "near": near and bool(strong or owner), "entries": [[r["id"], _first(r)] for r in entries[:4]],
                    "others": [r["id"] for r in owner[:4]], "detail": f"the text names {who} {'at' if near else 'in the same sentence as'} {c['text']}, but {what}"
                    + (f"; {names[0]} is an author of {', '.join(r['id'] for r in owner[:4])}" if owner else "")})
    return out


def typed_numbers(cites, fields):
    """Numbers typed by hand in a DOCX whose other citations are live fields: they do not renumber."""
    if not fields or not fields["managers"]:
        return []
    typed = [c for c in cites if c["system"] == "numeric" and not any(a < c["end"] and c["start"] < b for a, b in fields["live"])]
    total = sum(c["system"] == "numeric" for c in cites)
    if typed and len(typed) == total:
        return [{"type": "TYPED_NUMBER", "citation": typed[0]["id"], "detail": f"none of the {total} citation numbers in the text is a live field"}]
    return [{"type": "TYPED_NUMBER", "citation": c["id"], "detail": f"{c['text']} is typed text, not a {'/'.join(fields['managers'])} field, so it will not renumber: {c['context']}"}
            for c in typed]


def not_authors(refs):
    return [{"type": "NOT_AN_AUTHOR", "ref": r["id"], "detail": f"the author list holds a membership grade, not a person: {', '.join(r['not_authors'])}"}
            for r in refs if r.get("not_authors")]


def duplicates(refs):
    out = []
    for i, a in enumerate(refs):
        for b in refs[i + 1:]:
            if a.get("doi") and a["doi"] == b.get("doi"):
                out.append({"type": "DUPLICATE_REFERENCE", "ref": b["id"], "others": [a["id"]], "detail": f"same DOI as {a['id']}" + (", but the authors differ" if _other_people(a, b) else "")})
            elif a.get("title") and b.get("title") and norm_title(a["title"]) == norm_title(b["title"]):
                if _other_people(a, b):
                    out.append({"type": "SAME_TITLE_OTHER_AUTHORS", "ref": b["id"], "others": [a["id"]], "detail": f"same title as {a['id']} but another first author "
                                f"({_first(b)}, not {_first(a)}): one of the two entries probably has the wrong authors"})
                    continue
                same = a.get("year") == b.get("year") and norm(a.get("container")) == norm(b.get("container"))
                out.append({"type": "DUPLICATE_REFERENCE" if same else "POSSIBLE_VERSION_PAIR", "ref": b["id"], "others": [a["id"]],
                            "detail": f"same title as {a['id']}" + ("" if same else " but another year or venue (preprint, edition or reprint?)")})
            elif a.get("title") and b.get("title") and a.get("year") == b.get("year") and similarity(a["title"], b["title"]) > 0.93:
                out.append({"type": "SIMILAR_TITLE", "ref": b["id"], "others": [a["id"]], "detail": f"title nearly equal to {a['id']}: check whether they are one work"})
    return out
