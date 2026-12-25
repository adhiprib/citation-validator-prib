"""Style detection, format validation, CSL rendering and (only when authorised) conversion."""
import copy
import hashlib
import html
import pathlib
import re
import warnings
import xml.etree.ElementTree as ET

from .citations import expand, find_citations, link
from .common import norm, norm_title

CSL_DIR = pathlib.Path(__file__).resolve().parents[2] / "assets" / "csl"
NS = {"c": "http://purl.org/net/xbiblio/csl"}
ALIASES = {"vancouver": "nlm-citation-sequence", "asme": "american-society-of-mechanical-engineers",
           "asce": "american-society-of-civil-engineers", "acs": "american-chemical-society",
           "ama": "american-medical-association", "mla": "modern-language-association", "harvard": "harvard-cite-them-right",
           "chicago": "chicago-author-date", "apa7": "apa", "elsevier": "elsevier-vancouver"}


class StyleError(Exception):
    pass


# -- detection ------------------------------------------------------------------
_RX = {
    "ieee": [r"^(?:[A-Z]\.[ -]?)+\s?[^\W\d]", r"[“\"][^”\"]+,[”\"]", r"\bvol\. \w+, no\. \w+, pp?\. "],
    "vancouver": [r"^[^\W\d][\w'’\-]+(?: [^\W\d][\w'’\-]+)? [A-Z]{1,3}(?:,|\.)", r"\. (?:19|20)\d{2}(?: \w{3}(?: \d+)?)?;\d+", r";\d+(?:\([\w ]+\))?:[A-Za-z]?\d"],
    "apa": [r"^[^\W\d][\w'’\- ]+, (?:[A-Z]\. ?)+.*\((?:19|20)\d{2}[a-z]?(?:, [^)]*)?\)\. ", r"\((?:19|20)\d{2}[a-z]?\)\. (?![“\"])", r", ?\*{0,2}\d+\*{0,2}\([\w–-]+\), ?\w?\d+"],
    "harvard": [r"^[^\W\d][\w'’\- ]+, (?:[A-Z]\.? ?)+.*\((?:19|20)\d{2}[a-z]?\),? [‘'“]", r"[‘'][^’]{8,}[’'],", r"\d+\(\d+\), pp?\. "],
    "asme": [r"^[^\W\d][\w'’\-]+, (?:[A-Z]\.[ -]?)+", r", (?:19|20)\d{2}, [“\"]", r"\d+\(\w+\), pp?\. "],
    "asce": [r"^[^\W\d][\w'’\-]+, (?:[A-Z]\. ?)+", r"\. (?:\((?:19|20)\d{2}[a-z]?\)|(?:19|20)\d{2}[a-z]?)\. [“\"]", r"\d+ \(\d+\): "],
    "chicago": [r"^[^\W\d][\w'’\-]+, [A-Z][a-z]+", r"\. (?:19|20)\d{2}[a-z]?\. [“\"]", r"\d+ \(\d+\): \d+"],
    "mla": [r"^[^\W\d][\w'’\-]+, [A-Z][a-z]+", r"[“\"][^”\"]+\.[”\"]", r"vol\. \d+, no\. \w+, (?:\w+\.? )?(?:19|20)\d{2}, pp?\. "],
    "nature": [r"^[^\W\d][\w'’\-]+, (?:[A-Z]\.[ -]?)+", r"\*{0,2}\d+\*{0,2}, \w?\d+(?:[–-]\w?\d+)? \((?:19|20)\d{2}\)", r"\. (?![“\"])"],
    "acs": [r"; [^\W\d][\w'’\-]+, (?:[A-Z]\.)", r"\*{0,2}(?:19|20)\d{2}\*{0,2}, \*?\d+\*?(?: \(\w+\))?, "],
}
_SYSTEM = {"ieee": "bracket", "asme": "bracket", "vancouver": None, "nature": "superscript", "acs": "superscript",
           "apa": "author-year", "harvard": "author-year", "asce": "author-year", "chicago": "author-year", "mla": "author"}


def _strip(raw):
    return re.sub(r"^\s*(?:\[\d+\]|\(\d+\)|\d+[.)])\s+", "", raw)


def detect(cites, refs):
    counts = {}
    for c in cites:
        k = c["form"] if c["system"] == "numeric" else "author-year"
        counts[k] = counts.get(k, 0) + 1
    raws = [_strip(r["raw"]) for r in refs if not r.get("structured")]
    score = {}
    for s, rx in _RX.items():
        fit = sum(sum(bool(re.search(p, x)) for p in rx) / len(rx) for x in raws) / len(raws) if raws else 0
        want = _SYSTEM[s]
        if want and counts:
            fit += 0.25 if want == max(counts, key=counts.get) else -0.35
        score[s] = round(min(1, max(0, fit)), 2)
    rank = sorted(score.items(), key=lambda kv: -kv[1])
    system = max(counts, key=counts.get) if counts else ("numeric (from list labels)" if any(r.get("label") for r in refs) else None)
    mixed = len(counts) > 1 and min(counts.values()) / sum(counts.values()) >= 0.05
    top, second = rank[0], rank[1]
    ok = bool(raws) and top[1] >= 0.6
    conf = "high" if ok and top[1] >= 0.9 and top[1] - second[1] >= 0.2 and not mixed else "medium" if ok and top[1] - second[1] >= 0.1 else "low"
    return {"in_text_system": system, "in_text_counts": counts, "mixed_in_text": mixed, "style": top[0] if ok else None,
            "confidence": conf if ok else "low", "runner_up": second[0], "scores": dict(rank[:4]),
            "reason": (f"{top[0]} patterns fit {top[1]:.2f}, {second[0]} {second[1]:.2f}" if raws else "structured input has no visible style")
            + ("; several in-text systems are mixed" if mixed else "")}


# -- validation (read-only) --------------------------------------------------------
# Theses and reports have an institution where an article has a journal.
_NO_ARTICLE = re.compile(r"\b(?:universit\w+|institut\w*|polite[kc]h?ni[ck]\w*|sekolah tinggi|laborator\w+|laporan|technical report|tech\. rep|ph\.? ?d|m\.? ?sc|magister|sarjana)\b"
                         r"|//(?:repository|repositori|eprints?|etd|digilib|dspace)\.|/(?:eprints?|etd)/", re.I)


def validate(doc, cites, style=None):
    refs, out = doc["refs"], []

    def add(code, detail, **k):
        out.append({"code": code, "detail": detail, **k})
    kinds = {c["form"] if c["system"] == "numeric" else "author-year" for c in cites}
    if len(kinds) > 1:
        add("MIXED_IN_TEXT_STYLE", "in-text systems used together: " + ", ".join(sorted(kinds)))
    num = [c for c in cites if c["system"] == "numeric"]
    labels = [int(r["label"]) for r in refs if r.get("label")]
    if labels:
        dup = sorted({n for n in labels if labels.count(n) > 1})
        if dup:
            add("REPEATED_LIST_NUMBER", f"numbers used more than once: {dup}")
        gap = sorted(set(range(1, max(labels) + 1)) - set(labels))
        if gap:
            add("MISSING_LIST_NUMBER", f"numbers skipped: {gap}")
        if labels != sorted(labels):
            add("LIST_NOT_IN_NUMBER_ORDER", "the reference list is not in ascending order")
    if num:
        seen = []
        for c in num:
            ns = [i["number"] for i in c["items"]]
            for n in ns:
                if n not in seen:
                    if seen and n > max(seen) + 1 or not seen and n != 1:
                        add("ORDER_OF_APPEARANCE", f"{c['text']} appears before {(max(seen) if seen else 0) + 1} was cited", citation=c["id"])
                    seen.append(n)
            if len(ns) != len(set(ns)):
                add("REPEATED_IN_CLUSTER", f"{c['text']} repeats a number", citation=c["id"])
            if re.search(r"[–-]", c["text"]) and any(a > b for a, b in re.findall(r"(\d+)\s*[–-]\s*(\d+)", c["text"]) for a, b in [(int(a), int(b))]):
                add("REVERSED_RANGE", f"{c['text']} runs backwards", citation=c["id"])
            if re.search(r"\d\s*,\s*\d", c["text"]) and sorted(ns) == list(range(min(ns), max(ns) + 1)) and len(ns) > 2 and not re.search(r"[–-]", c["text"]):
                add("RANGE_NOT_COLLAPSED", f"{c['text']} is usually written as a range", citation=c["id"])
    ay = [c for c in cites if c["system"] == "author-year"]
    if ay and not labels:
        keys = [norm((r["authors"] or [{"family": ""}])[0]["family"]) for r in refs]
        bad = [refs[i + 1]["id"] for i in range(len(keys) - 1) if keys[i] and keys[i + 1] and keys[i] > keys[i + 1]]
        if bad:
            add("NOT_ALPHABETICAL", "out of alphabetical order at: " + ", ".join(bad))
    groups = {}
    for r in refs:
        if r.get("authors") and r.get("year"):
            groups.setdefault((tuple(norm(a["family"]) for a in r["authors"]), r["year"]), []).append(r)
    if ay:
        for (_, y), g in groups.items():
            if len(g) > 1 and len({r.get("year_suffix") for r in g}) < len(g):
                add("SUFFIX_NEEDED", f"{', '.join(r['id'] for r in g)} share authors and year {y}: add a/b suffixes")
        for c in ay:
            for i in c["items"]:
                r = next((r for r in refs if r["id"] in i.get("ref_ids", [])), None)
                if r and len(r["authors"]) >= 3 and not i["etal"] and len(i["names"]) == 1:
                    add("ET_AL_MISSING", f"{c['text']}: {r['id']} has {len(r['authors'])} authors", citation=c["id"])
                if r and len(r["authors"]) == 2 and i["etal"]:
                    add("ET_AL_FOR_TWO_AUTHORS", f"{c['text']}: {r['id']} has two authors", citation=c["id"])
        amp = {("&" if "&" in c["text"] else "and" if " and " in c["text"] else "dan") for c in ay if c["form"] == "parenthetical" and re.search(r" (?:&|and|dan) ", c["text"])}
        if len(amp) > 1:
            add("MIXED_CONJUNCTION", "parenthetical citations mix " + " / ".join(sorted(amp)))
    forms = {("https" if "https://doi.org/" in r["raw"] else "dx" if "dx.doi.org" in r["raw"] else "doi:") for r in refs if r.get("doi") and not r.get("structured")}
    if len(forms) > 1:
        add("MIXED_DOI_FORM", "DOIs are written in several forms: " + ", ".join(sorted(forms)))
    if style in _RX:
        for r in refs:
            if not r.get("structured"):
                miss = [i + 1 for i, p in enumerate(_RX[style]) if not re.search(p, _strip(r["raw"]))]
                if len(miss) * 2 > len(_RX[style]):
                    add("ENTRY_UNLIKE_STYLE", f"{r['id']} does not look like {style}", ref=r["id"])
    for r in refs:
        lack = [k for k in ("authors", "title", "year") if not r.get(k)]
        if lack:
            add("INCOMPLETE_ENTRY", f"{r['id']} lacks: {', '.join(lack)} (not filled in)", ref=r["id"])
        if r.get("kind") == "article" and not r.get("container") and not _NO_ARTICLE.search(r["raw"]):
            add("NO_CONTAINER", f"{r['id']} names no journal, proceedings or other publication (not filled in)", ref=r["id"])
    return out


# -- CSL --------------------------------------------------------------------------
def style_path(name):
    p = pathlib.Path(name)
    if p.suffix == ".csl":
        if p.exists():
            return p
        raise StyleError(f"CSL file not found: {name}")
    key = ALIASES.get(name.lower(), name.lower())
    p = CSL_DIR / f"{key}.csl"
    if not p.exists():
        raise StyleError(f"no bundled style '{name}'. Bundled: {', '.join(sorted(x.stem for x in CSL_DIR.glob('*.csl')))}. "
                         "Pass a path to a .csl file for any other journal")
    return p


def style_info(name):
    p = style_path(name)
    data = p.read_bytes()
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise StyleError("CSL file contains a DTD; refused")
    root = ET.fromstring(data)
    parent = root.find("c:info/c:link[@rel='independent-parent']", NS)
    if parent is not None:
        raise StyleError(f"this is a dependent style; download its parent: {parent.get('href')}")
    cit, lay = root.find("c:citation", NS), root.find("c:citation/c:layout", NS)
    cat = root.find("c:info/c:category[@citation-format]", NS)
    return {"path": str(p), "title": root.findtext("c:info/c:title", "", NS), "updated": root.findtext("c:info/c:updated", "", NS),
            "sha256": hashlib.sha256(data).hexdigest(), "format": cat.get("citation-format") if cat is not None else None,
            "collapse": cit.get("collapse") or "", "prefix": lay.get("prefix") or "", "suffix": lay.get("suffix") or "",
            "delimiter": lay.get("delimiter") or "", "superscript": lay.get("vertical-align") == "sup",
            "locale": root.get("default-locale") or "en-US", "sorted_list": root.find("c:bibliography/c:sort", NS) is not None}


_CSLTYPE = {"article": "article-journal", "book": "book", "proceedings": "paper-conference", "thesis": "thesis", "report": "report",
            "webpage": "webpage", "preprint": "article", "regulation": "legislation"}


def to_csl(ref):
    """CSL JSON from the fields at hand. Missing fields stay missing."""
    it = {"id": ref["id"].lower(), "type": _CSLTYPE.get(ref.get("kind"), "article-journal"), "title": ref.get("title"),
          "author": [{"family": a["family"], **({"given": a["given"]} if a.get("given") else {})} for a in ref.get("authors") or []],
          "container-title": ref.get("container"), "publisher": ref.get("publisher"), "volume": ref.get("volume"), "issue": ref.get("issue"),
          "page": (ref.get("pages") or "").replace("–", "-").replace("—", "-") or None, "DOI": ref.get("doi"),
          "URL": None if ref.get("doi") else ref.get("url"), "edition": ref.get("edition"),
          "issued": {"date-parts": [[ref["year"]]]} if ref.get("year") else None}
    return {k: v for k, v in it.items() if v}


class Engine:
    """citeproc-py for each entry; suffix order (as listed), number collapsing and clusters are done here.
    citeproc-py gives suffixes in order of citation, so its own letters are removed first."""

    def __init__(self, style, refs):
        try:
            from citeproc import Citation, CitationItem, CitationStylesBibliography, CitationStylesStyle, formatter
            from citeproc.source.json import CiteProcJSON
        except ImportError as e:
            raise StyleError("rendering needs citeproc-py (pip install citeproc-py). Checking works without it") from e
        self.info = style_info(style)
        self.numeric = self.info["format"] == "numeric"
        self.refs, self.C, self.I = {r["id"]: r for r in refs}, Citation, CitationItem
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            st = CitationStylesStyle(self.info["path"], validate=False)
            self.bib = CitationStylesBibliography(st, CiteProcJSON([to_csl(r) for r in refs]), formatter.html)
        self.order, self.registered = [], {}
        self.suffix = {r["id"]: "" for r in refs}

    def register(self, ids):
        for i in ids:
            if i not in self.order:
                self.order.append(i)
                self.registered[i] = self.C([self.I(i.lower())])
                self.bib.register(self.registered[i])

    def set_suffixes(self):
        """Give a, b, ... in list order to works whose rendered citation would be the same."""
        if self.info["sorted_list"]:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                self.bib.sort()
        pos = [k.upper() for k in self.bib.keys]
        same = {}
        for i in self.order:
            self.suffix[i] = ""
            same.setdefault(self._one(i), []).append(i)
        for g in same.values():
            if len(g) > 1:
                for k, i in enumerate(sorted(g, key=pos.index)):
                    self.suffix[i] = chr(97 + k)

    def _one(self, i):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            s = str(self.bib.cite(self.registered[i], lambda x: None))
        s = html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
        p, x = self.info["prefix"], self.info["suffix"]
        s = s[len(p):] if p and s.startswith(p) else s
        s = s[:-len(x)] if x and s.endswith(x) else s
        s = re.sub(r"((?:1[6-9]|20)\d{2})[a-z]\b", r"\1", s)
        if self.suffix[i]:
            s = re.sub(r"((?:1[6-9]|20)\d{2})(?!.*\d{4})", lambda m: m[1] + self.suffix[i], s)
        return s

    def cluster(self, items):
        """items: [(ref_id, locator, prefix)] -> citation text"""
        d, info = self.info["delimiter"], self.info
        if not self.numeric:
            body = (d or "; ").join((f"{p} " if p else "") + self._one(i) + (f", {loc}" if loc else "") for i, loc, p in items)
            return f"{info['prefix']}{body}{info['suffix']}"
        num = {i: k for k, i in enumerate(self.order, 1)}
        items = sorted(dict((x[0], x) for x in items).values(), key=lambda x: num[x[0]])
        parts, k = [], 0
        own = self._one(items[0][0])  # IEEE prints the brackets around every number
        lb, rb = ("[", "]") if own.startswith("[") else ("", "")
        while k < len(items):
            j = k
            while j + 1 < len(items) and num[items[j + 1][0]] == num[items[j][0]] + 1 and not items[j][1] and not items[j + 1][1]:
                j += 1
            loc = lambda x: "" if not x[1] else f"({x[1]})" if info["superscript"] else ", " + x[1]
            f = lambda x: f"{lb}{num[x[0]]}{loc(x)}{rb}"
            if j - k >= 2 and (info["collapse"] == "citation-number" or lb):
                parts.append(f(items[k]) + "–" + f(items[j]))
            else:
                parts += [f(x) for x in items[k:j + 1]]
            k = j + 1
        body = (d or ",").join(parts)
        return f"^{body}^" if info["superscript"] else f"{info['prefix']}{body}{info['suffix']}"

    def bibliography(self):
        """[(ref_id, plain text)] in list order"""
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            if self.info["sorted_list"]:
                self.bib.sort()
            keys = [k.upper() for k in self.bib.keys]
            out = []
            for i, e in zip(keys, self.bib.bibliography()):
                s = re.sub(r"</?i>", "*", str(e))
                s = html.unescape(re.sub(r"<[^>]+>", "", s))
                s = re.sub(r"\s+", " ", s).strip()
                s = re.sub(r"(?<!\.)\.\.(?!\.)", ".", s)
                if self.info["locale"] == "en-US":  # American styles put the comma or full stop inside the quotes
                    s = re.sub(r"(?<![?!.,])”([.,])", r"\1”", s)
                    s = re.sub(r"([?!])”\.", r"\1”", s)
                if self.suffix[i]:
                    s = re.sub(r"(?<![\d/.–-])" + str(self.refs[i]["year"]) + r"[a-z]?(?![\d\w])", lambda m: m[0][:4] + self.suffix[i], s, count=1)
                if self.numeric:
                    n = self.order.index(i) + 1
                    s = re.sub(r"^\s*[\[(]?\d+[\]).]?\s*", "", s)
                    s = f"[{n}] {s}" if "[" in self._one(i) + self.info["prefix"] else f"{n}. {s}"
                out.append((i, s))
        return out


# -- conversion ----------------------------------------------------------------------
def _pairs(c):
    return sorted({(tuple(i["ref_ids"]), i.get("locator") or "") for i in c["items"]})


def _identity_problem(old, new):
    """None when every old citation still leads to the same sources and pages, in the same order.
    One cluster may come back as several ("[2], [3, p. 4]"), so items are consumed one by one."""
    flat = [p for c in new for p in _pairs(c)]
    for c in old:
        want = _pairs(c)
        got, flat = sorted(flat[:len(want)]), flat[len(want):]
        if got != want:
            return f"{c['text']}: {want} -> {got}"
    return f"extra citations: {flat}" if flat else None


def convert(doc, cites, style, authorised=False):
    """Return a proposal; the caller writes it to a new file. The source document is never changed."""
    if not authorised:
        raise StyleError("conversion changes the manuscript's citations; it needs the user's explicit consent (--i-confirm-conversion)")
    refs = copy.deepcopy(doc["refs"])
    if not doc["body"]:
        raise StyleError("no body text: use 'render' for a reference list alone")
    bad = [c["text"] for c in cites for i in c["items"] if len(i["ref_ids"]) != 1]
    if bad:
        raise StyleError("resolve orphan or ambiguous citations first: " + "; ".join(sorted(set(bad))[:8]))
    if not cites:
        raise StyleError("no in-text citations were found")
    lacking = [r["id"] for r in refs if not (r.get("authors") and r.get("title") and r.get("year"))]
    if lacking:
        raise StyleError("these entries lack author, title or year, and nothing is invented to fill them: " + ", ".join(lacking))
    eng = Engine(style, refs)
    if eng.info["format"] not in ("numeric", "author-date"):
        raise StyleError(f"'{eng.info['format']}' styles have no year or number in the text, so links cannot be checked; "
                         "use 'render' for the list and edit the text citations by hand")
    eng.register([i["ref_ids"][0] for c in cites for i in c["items"]])
    uncited = [r["id"] for r in refs if r["id"] not in eng.order]
    eng.register(uncited)
    if not eng.numeric:
        eng.set_suffixes()
    body, new, shift = doc["body"], [], 0
    changes = []
    for c in cites:
        items = [(i["ref_ids"][0], i.get("locator"), i.get("prefix") or "") for i in c["items"]]
        t = eng.cluster(items)
        if c["form"] == "narrative":
            who = re.match(r"(.*?)\s?\((?=\d{4})", c["text"], re.S)[1]
            if eng.numeric:
                t = f"{who} {t}" if not eng.info["superscript"] else who + t
            else:
                loc = c["items"][-1].get("locator")
                t = f"{who} (" + ", ".join(f"{eng.refs[i]['year']}{eng.suffix[i]}" for i, _, _ in items) + (f", {loc}" if loc else "") + ")"
        a, b = c["start"], c["end"]
        if eng.info["superscript"] and c["form"] != "superscript" and body[a - 1:a] == " " and c["form"] != "narrative":
            a -= 1
        if not eng.info["superscript"] and c["form"] == "superscript" and body[a - 1:a].strip():
            t = " " + t
        new.append((a, b, t))
        changes.append({"citation": c["id"], "old": c["text"], "new": t.strip(), "refs": [i[0] for i in items]})
    text, pos = "", 0
    for a, b, t in new:
        text += body[pos:a] + t
        pos = b
    text += body[pos:]
    biblio = eng.bibliography()
    s, e = doc["ref_span"]
    full = text + doc["text"][len(body):s].rstrip() + "\n\n" + "\n\n".join(x for _, x in biblio) + "\n\n" + doc["text"][e:].lstrip("\n")
    # Prove that every citation still points at the same source.
    check = copy.deepcopy(refs)
    for r in check:
        r["label"] = str(eng.order.index(r["id"]) + 1) if eng.numeric else None
        r["year_suffix"] = eng.suffix[r["id"]]
    again = find_citations(text, len(refs), eng.numeric)
    link(again, check)
    problem = _identity_problem(cites, again)
    if problem:
        raise StyleError("identity check failed, nothing was written: " + problem)
    return {"style": eng.info, "text": full, "changes": changes, "bibliography": biblio, "uncited": uncited,
            "mapping": [{"ref": r["id"], "old_label": r.get("label"), "new_label": (str(eng.order.index(r["id"]) + 1) if eng.numeric
                         else eng._one(r["id"])), "title": r.get("title")} for r in refs], "identity_preserved": True}


def render(refs, style):
    ok = [r for r in refs if r.get("title")]
    eng = Engine(style, ok)
    eng.register([r["id"] for r in ok])
    if not eng.numeric:
        eng.set_suffixes()
    return eng.info, eng.bibliography(), [r["id"] for r in refs if not r.get("title")]
