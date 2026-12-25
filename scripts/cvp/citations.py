"""In-text citations: extraction and matching with the reference list."""
import re

from .common import norm, norm_title, similarity

_N = r"\d{1,3}"
_LIST = rf"{_N}(?:\s*[,;–—-]\s*{_N})*"
_LOC = r"(?:,\s*(?P<loc>(?:pp?|hlm|hal|sec|ch|bab|fig|gambar|tabel|table|eq)\.?\s*[\w.–-]+))?"
BRACKET = re.compile(rf"\[(?P<n>{_LIST}){_LOC}\](?:\s?(?P<sep>[–—-])\s?\[(?P<n2>{_N})\])?")
PAREN = re.compile(rf"(?<![\w\]])\((?P<n>{_LIST}){_LOC}\)")
CARET = re.compile(rf"(?:\^|<sup>)\s?(?P<n>{_LIST})\s?(?:\((?P<loc>(?:pp?|hlm|hal)\.?\s*[\w.–-]+)\))?(?:\^|</sup>)")
_SUPS = "⁰¹²³⁴⁵⁶⁷⁸⁹"
USUP = re.compile(rf"(?<=[A-Za-z.,;:)”\"])(?P<n>[{_SUPS}]+(?:[˒,⁻–-][{_SUPS}]+)*)")
_NAME = r"(?:(?:van|von|de|der|den|di|da|la|le|el|al|bin)[ -])*[^\W\d_a-z][\w'’\-]+(?: [^\W\d_a-z][\w'’\-]+){0,2}"
_ETAL = r"(?:,? (?:et al|dkk|and others|dan kawan-kawan)\.?,?)"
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
                issues.append({"type": "ORPHAN_CITATION", "citation": c["id"], "detail": f"{tag} has no entry in the reference list"
                               + (f"; same first author but another year: {', '.join(near)}" if near else "")})
            elif len(hit) > 1:
                issues.append({"type": "AMBIGUOUS_CITATION", "citation": c["id"], "detail": f"{tag} fits {', '.join(it['ref_ids'])}"})
            used.update(it["ref_ids"])
    if cites:
        issues += [{"type": "UNCITED_REFERENCE", "ref": r["id"], "detail": "in the list but never cited in the text"}
                   for r in refs if r["id"] not in used]
    return issues + duplicates(refs)


def duplicates(refs):
    out = []
    for i, a in enumerate(refs):
        for b in refs[i + 1:]:
            if a.get("doi") and a["doi"] == b.get("doi"):
                out.append({"type": "DUPLICATE_REFERENCE", "ref": b["id"], "detail": f"same DOI as {a['id']}"})
            elif a.get("title") and b.get("title") and norm_title(a["title"]) == norm_title(b["title"]):
                same = a.get("year") == b.get("year") and norm(a.get("container")) == norm(b.get("container"))
                out.append({"type": "DUPLICATE_REFERENCE" if same else "POSSIBLE_VERSION_PAIR", "ref": b["id"],
                            "detail": f"same title as {a['id']}" + ("" if same else " but another year or venue (preprint, edition or reprint?)")})
            elif a.get("title") and b.get("title") and a.get("year") == b.get("year") and similarity(a["title"], b["title"]) > 0.93:
                out.append({"type": "SIMILAR_TITLE", "ref": b["id"], "detail": f"title nearly equal to {a['id']}: check whether they are one work"})
    return out
