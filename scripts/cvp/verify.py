"""Existence, metadata and publication-integrity checks. No status is given without recorded evidence."""
import re

from . import sources as S
from .common import (FUNCTION_WORDS, INSTITUTION, container_relation, is_series, language, name_tokens, other_script, norm, number_match, number_norm, pages_norm, same_person, same_words, similarity, title_parts, title_relation, clean_doi)
from .net import AccessError

SEARCH = {"crossref": S.crossref_search, "doaj": S.doaj_search, "openalex": S.openalex_search, "europepmc": S.europepmc_search,
          "semanticscholar": S.s2_search, "openlibrary": S.openlibrary_search}
DEFAULT_SOURCES = ("crossref", "doaj", "openalex", "europepmc", "semanticscholar", "openlibrary")
HARD_TO_INDEX = {"thesis", "regulation", "report", "webpage"}


def best_title(ref, rec):
    order = {"exact": 0, "subtitle": 1, "added_subtitle": 2, "truncated": 3, "cut_record": 4, "similar": 5, "different": 6, "unknown": 7}
    titles = [t for t in [rec.get("title"), *rec.get("alt_titles", [])] if t]
    rel = min((title_relation(ref.get("title"), t) for t in titles), key=order.get, default="unknown")
    if rel not in ("exact", "subtitle") and ref.get("bracket_title") and any(title_relation(f"{ref['title']} [{ref['bracket_title']}]", t) == "exact" for t in titles):
        return "exact"  # brackets that belong to the title
    if rel not in ("exact", "subtitle"):  # one side gives the title in two languages
        recorded = titles + [p for t in titles for p in title_parts(t)]
        known = [any(title_relation(c, t) == "exact" for t in recorded) for c in title_parts(ref.get("title")) or [ref.get("title")]]
        if all(known):
            return "exact"
        if any(known):  # the second title is not on record, so it may be invented
            return "added_subtitle"
    if rel in ("different", "unknown", "similar", "truncated") and not ref.get("structured"):
        # Parsing may have cut the title badly: a long recorded title that appears whole in the raw entry counts.
        raw = f" {norm(ref['raw'])} "
        guessed = rel == "unknown" or "author/title boundary guessed" in ref.get("parse_notes", []) or len(norm(ref.get("title")).split()) <= 2
        if guessed and any(len(norm(t).split()) >= 5 and f" {norm(t)} " in raw for t in titles):
            return "exact"
    return rel


def compare(ref, rec):
    """List of field results: ok | minor | major | n/a (n/a: missing on one side)."""
    out = []

    def add(field, cited, found, result, note=""):
        out.append({"field": field, "cited": cited, "recorded": found, "result": result, "note": note})

    rel = best_title(ref, rec)
    add("title", ref.get("title"), rec.get("title"),
        {"exact": "ok", "subtitle": "ok", "added_subtitle": "minor", "truncated": "major", "cut_record": "major", "similar": "minor", "different": "major"}.get(rel, "n/a"),
        {"subtitle": "the citation omits a recorded subtitle", "similar": "wording differs slightly",
         "added_subtitle": "extra subtitle or second title absent from this record. Check the publisher's full title before editing",
         "cut_record": "the recorded title stops inside the cited one and may be incomplete. Check the publisher's full title before editing",
         "truncated": "the cited title is the start of a longer one on record"}.get(rel, ""))

    second = ref.get("bracket_title")
    if second and not any(title_relation(second, t) in ("exact", "subtitle") or title_relation(f"{ref.get('title')} [{second}]", t) == "exact" for r in [rec.get("title"), *rec.get("alt_titles", [])] if r for t in [r, *title_parts(r)]):
        # APA asks the writer to add a translation in brackets, so it is often absent from the record. It is named, not counted as an error.
        add("bracket_title", second, None, "n/a", "the title in brackets is not on record")

    ca, ra = ref.get("authors") or [], rec.get("authors") or []
    known = 0  # cited authors that are on record
    # Some journals register the authors' affiliation as an extra author.
    if not any(INSTITUTION.search(a["family"]) for a in ca):
        ra = [a for a in ra if not INSTITUTION.search(f"{a['given']} {a['family']}")] or ra
    cited = "; ".join(a["family"] for a in ca) + (" et al." if ref.get("authors_truncated") else "")
    found = "; ".join(a["family"] or a["given"] for a in ra)
    if not ca or not ra:
        add("authors", cited, found, "n/a")
    else:
        first = same_person(ca[0], ra[0])
        order = ("match", "order", "initials", "no")
        best = [min((same_person(a, r) for r in ra), key=order.index) for a in ca]
        unknown = [a["family"] for a, b in zip(ca, best) if b == "no"]
        known = len(ca) - len(unknown)
        full = lambda a: " ".join(filter(None, (a["given"], a["family"])))
        parts = [f"{text}: {', '.join(names)}" for text, names in (
            ("family and given name have changed places", [full(a) for a, b in zip(ca, best) if b == "order"]),
            ("same family name, other initials", [full(a) for a, b in zip(ca, best) if b == "initials"])) if names]
        if first == "no" and len(unknown) == len(ca):
            add("authors", cited, found, "major", "no cited author is on record")
        elif first == "no":
            add("authors", cited, found, "major", "first author differs")
        elif unknown and rec.get("source") == "openlibrary" and len(ra) < len(ca) and all(b != "no" for b in best[:len(ra)]):
            add("authors", cited, found, "minor", "the library catalogue lists fewer authors and may be incomplete; not on record: " + ", ".join(unknown))
        elif unknown:
            add("authors", cited, found, "major", "not on record: " + ", ".join(unknown))
        elif not ref.get("authors_truncated") and len(ca) != len(ra):
            add("authors", cited, found, "minor", f"{len(ca)} cited, {len(ra)} on record")
        else:
            add("authors", cited, found, "minor" if parts else "ok", "; ".join(parts))

    y, ys = ref.get("year"), rec.get("years") or []
    if not y or not ys:
        add("year", y, ys, "n/a")
    elif y in ys:
        add("year", y, ys, "ok")
    else:
        near = min(abs(y - k) for k in ys) == 1
        add("year", y, ys, "minor" if near else "major", "one year apart: online-first and print dates may differ" if near else "")

    if rel in ("truncated", "cut_record") and (known or _r(out, "authors") in ("ok", "minor")) and _r(out, "year") in ("ok", "minor"):
        # A cut-off title, not another work: the year and at least one author agree. A damaged author list stays a conflict of its own.
        out[0]["result"] = "minor"

    c, rc = ref.get("container"), rec.get("container") or []
    event = ref.get("kind") == "proceedings" or "proceedings" in (rec.get("type") or "")
    names = {container_relation(c, k, event) for k in rc if other_script(c) == other_script(k)} - {None} if c else set()
    name = next((k for k in ("same", "variant", "partial", "different") if k in names), None)
    slot = len(out)
    add("container", c, rc[0] if rc else None, {"same": "ok", None: "n/a", "different": "major"}.get(name, "minor"),
        {"variant": "the names differ in a generic word, a subtitle or an addition", "partial": "one name leaves out words of the other"}.get(name, ""))
    for f in ("volume", "issue"):
        a, b = number_norm(ref.get(f)), number_norm(rec.get(f))
        add(f, ref.get(f), rec.get(f), "n/a" if not a or not b else "ok" if number_match(ref.get(f), rec.get(f)) else "major")
    a, b = pages_norm(ref.get("pages")), pages_norm(rec.get("pages"))
    if not a or not b:
        add("pages", ref.get("pages"), rec.get("pages"), "n/a")
    else:
        part = a.split("-")[0] == b.split("-")[0] and ("-" in a) != ("-" in b)
        # Some publishers register pages 1-8 while the article is cited by its number, which is also part of the DOI.
        number = next((x for x, y in ((a, b), (b, a)) if re.fullmatch(r"[a-z]?\d{4,}", x) and y.startswith("1-")), None)
        if number and re.search(rf"(?<!\d){number}(?!\d)", rec.get("doi") or ""):
            add("pages", ref.get("pages"), rec.get("pages"), "n/a", "one side gives the article number, the other the page count")
        elif any("-" not in x and re.match(r"1-\d", y) for x, y in ((a, b), (b, a))):
            add("pages", ref.get("pages"), rec.get("pages"), "minor", "one side may give the article number, the other the page count")
        else:
            add("pages", ref.get("pages"), rec.get("pages"), "ok" if a == b or part else "major", "one side gives the first page only" if part else "")
    if name == "variant" and all(_r(out, f) != "major" for f in ("volume", "issue", "pages")) and "ok" in (_r(out, "volume"), _r(out, "pages")):
        # Same volume or pages as well: most likely one journal under two spellings, but the record does not confirm the printed name.
        out[slot].update(result="n/a", note="the record has a slightly different name; volume or pages agree")
    if name == "different" and other_script(c) and not all(map(other_script, rc)):
        out[slot].update(result="minor", note="the record also has the name in Latin letters, so this may be the same journal in another language")
    if name == "different" and ref.get("in_event") and any(map(is_series, rc)) and not is_series(c) and _r(out, "pages") == "ok" and _r(out, "volume") != "major":
        # The citation names the event, the record names the series that printed its papers: nothing to compare.
        out[slot].update(result="n/a", note="the citation names the conference, the record the series that printed it")
    if rel == "truncated" and _same_doi(ref, rec) and out[0]["result"] == "major":
        # The DOI is right only if more than the first words of a title says so. An invented entry can start like a real title.
        fits = [f for f in ("pages", "volume", "year") if _r(out, f) == "ok" or f == "year" and _r(out, f) == "minor"]
        if fits if known else "pages" in fits and len(fits) > 1:
            out[0]["result"] = "minor"
    # One group often prints twin papers in a year ("Effect of temperature on ...", "Effect of pressure on ..."), so the place has to agree too.
    place = {_r(out, "volume"), _r(out, "pages")}
    if rel == "different" and _same_doi(ref, rec) and _r(out, "authors") in ("ok", "minor") and _r(out, "year") in ("ok", "minor") \
            and "ok" in place and "major" not in place and _most_words(ref, rec):
        out[0].update(result="minor", note="the recorded title has other or more words; the DOI, authors, year and volume or pages agree")
    if ref.get("doi") and rec.get("doi"):
        add("doi", ref["doi"], rec["doi"], "ok" if ref["doi"] == rec["doi"] else "major")
    k, t = ref.get("kind"), (rec.get("type") or "")
    pre = t in ("posted-content", "preprint")
    if t and k in ("article", "preprint", "book", "thesis"):
        clash = (k == "article" and (pre or t in ("book", "monograph"))) or (k == "preprint" and t == "journal-article") \
            or (k == "book" and t == "journal-article") or (k == "thesis" and t in ("journal-article", "book"))
        add("type", k, t, "minor" if clash else "ok", "document type differs (preprint and journal versions are separate records)" if clash else "")
    return out


def _most_words(ref, rec):
    """At least four fifths of the cited title's words are in the recorded title. Words such as "of" do not count."""
    a, b = (set(norm(x.get("title")).split()) - FUNCTION_WORDS for x in (ref, rec))
    return len(a) >= 5 and len(a & b) >= 0.8 * len(a)


def _same_doi(ref, rec):
    return bool(ref.get("doi")) and ref["doi"] == rec.get("doi")


def _r(cmp_, field):
    return next((c["result"] for c in cmp_ if c["field"] == field), "n/a")


def _is_volume_of(ref, rec):
    """"Set: Volume 2: Name" against a catalogue record of the set whose contents list "v. 2. Name"."""
    number = re.compile(r"^\s*(?:v|vol|volume|part|pt|jilid|band|bd)\b\.?\s*\d+\s*[.:,]?\s*", re.I)
    names = {norm(number.sub("", p)) for p in rec.get("parts") or []} - {""}
    return norm(number.sub("", re.split(r":\s*", ref.get("title") or "")[-1])) in names


def _unchecked(cmp_):
    """Fields that the citation gives and the record cannot confirm. Agreement elsewhere says nothing about them."""
    return [c["field"] for c in cmp_ if c["result"] == "n/a" and c["cited"]]


def _names_in_other_script(ref, rec):
    """The record writes an author in Cyrillic, Arabic or another script, so Latin names cannot be compared with it."""
    return not any(other_script(a["family"]) for a in ref.get("authors") or []) and any(other_script(a["family"]) for a in rec.get("authors") or [])


def _other_language(a, b):
    la, lb = language(a), language(b)
    return la != lb and (None not in (la, lb) or "other script" in (la, lb))


def _translated(ref, rec, cmp_):
    """A search result under a title in another language. Without an identifier everything else has to lead to the same article."""
    ca, ra = ref.get("authors") or [], rec.get("authors") or []
    known = sum(any(same_person(a, r) != "no" for r in ra) for a in ca)
    return _r(cmp_, "title") == "major" and all(_r(cmp_, f) == "ok" for f in ("container", "year", "volume", "pages")) \
        and (known > 1 or known == len(ca) == len(ra) == 1) and _other_language(ref.get("title"), rec.get("title"))


def open_fields(result, *kinds):
    """The unchecked and unread fields of the cited work. The gaps in the record of another work do not matter."""
    return [f for k in kinds or ("unchecked", "unread") for f in result.get(k) or []] if _r(result["comparison"], "title") != "major" else []


def web_only(result):
    """True when the work is confirmed by nothing but a web page that the assistant opened. A person should open that page once."""
    return result["status"] == "VERIFIED" and bool(result["evidence"]) and all(e["source"] == "web" for e in result["evidence"])


def to_confirm(result):
    """Comparison rows of a printed journal name or second title that the record does not confirm. The work was found, yet a person has to look at these."""
    return [c for c in result["comparison"] if c["field"] in ("container", "bracket_title") and c["field"] in open_fields(result, "unchecked")]


def _unread(ref, cmp_):
    """Fields that the record has and that could not be read in the entry: absent there, or in a form the parser does not know."""
    if ref.get("kind") not in ("article", "proceedings"):
        return []
    return [c["field"] for c in cmp_ if c["field"] in ("volume", "pages") and c["recorded"] and not c["cited"]]


def _names_container(raw, names):
    """The entry prints one of these names as whole words, not merely inside its DOI or a link."""
    text = f" {norm(re.sub(r'(?:https?://|www[.]|doi:? *10[.]|10[.][0-9]{4,9}/)[^ ]+', ' ', raw, flags=re.I))} "
    return any(norm(n) and f" {norm(n)} " in text for n in names or [])


def missing_container(ref_raw, result):
    """The recorded journal, when an article entry names none. None if the entry seems to hold it after all."""
    rec = result.get("record") or {}
    c = next((c for c in result["comparison"] if c["field"] == "container"), None)
    if not c or c["cited"] or not c["recorded"] or rec.get("type") not in ("journal-article", "proceedings-article", None) or rec.get("isbn"):
        return None
    if _names_container(ref_raw, rec["container"]) or result["status"] not in ("VERIFIED", "METADATA_MISMATCH") or _r(result["comparison"], "title") == "major":
        return None
    return c["recorded"]


def holds_container(result):
    """True when an entry without a readable journal is no article on record, or holds the recorded name after all."""
    rec = result.get("record") or {}
    return bool(rec.get("isbn") or rec.get("type") not in ("journal-article", "proceedings-article", "", None)
                or _names_container(result["raw"], rec.get("container")))


def names_fit_records(issue, results):
    """True when the researcher named in the text is an author on record, so that the list has the wrong authors, not the text."""
    ids = {i for i, _ in issue.get("entries", [])}
    for x in results:
        if x["id"] in ids and x["record"] and _r(x["comparison"], "title") in ("ok", "minor"):
            on_record = set().union(*(name_tokens(a) for a in x["record"]["authors"] or [{}]))
            if any({t for t in norm(n).split() if len(t) > 1} & on_record for n in issue["names"]):
                return True
    return False


def is_match(cmp_):
    """Strong identity: same title plus first author or year, and neither contradicts badly."""
    return _r(cmp_, "title") == "ok" and _r(cmp_, "authors") in ("ok", "minor", "n/a") and _r(cmp_, "year") in ("ok", "minor", "n/a") \
        and "ok" in (_r(cmp_, "authors"), _r(cmp_, "year"))


def integrity(records, checked):
    """checked: sources that do carry notices and that answered for this very work."""
    notices, kinds = [], set()
    for r in records:
        for n in r.get("notices") or []:
            t = (n.get("type") or "").lower().replace("-", "_").replace(" ", "_")
            if t == "partial_retraction":
                kinds.add("CORRECTED")
            elif "retract" in t or t in ("withdrawal", "removal"):
                kinds.add("RETRACTED")
            elif "concern" in t:
                kinds.add("EXPRESSION_OF_CONCERN")
            elif any(w in t for w in ("correct", "corrigend", "errat", "addend", "clarif")):
                kinds.add("CORRECTED")
            else:
                continue
            notices.append({**n, "source": r["source"], "evidence_url": r["evidence_url"], "accessed": r["accessed"]})
        if r.get("retracted") or norm(r.get("title")).startswith(("retracted ", "withdrawn ")):
            kinds.add("RETRACTED")
            notices.append({"type": "retraction flag", "source": r["source"], "evidence_url": r["evidence_url"], "accessed": r["accessed"]})
    status = next((k for k in ("RETRACTED", "EXPRESSION_OF_CONCERN", "CORRECTED") if k in kinds),
                  "NO_NOTICE_FOUND" if checked else "UNKNOWN")
    note = {"NO_NOTICE_FOUND": "No notice in " + ", ".join(checked) + ". This does not prove that none exists.",
            "UNKNOWN": "No source that carries retraction notices could be checked for this work."}.get(status, "")
    return {"status": status, "notices": notices, "checked": checked, "note": note}


def verify(ref, client, use=DEFAULT_SOURCES, manual=(), leads=(), web_note=None):
    """manual: records the assistant read elsewhere (publisher page, GARUDA, a library catalogue, Scite).
    leads: records from a search the assistant ran (SciSpace, the web). They are candidates like any other search result.
    web_note: {"outcome", "detail"} of the assistant's web search for this entry, if it ran one."""
    log, resolved, findings = [], [], []

    def ask(name, fn, *a):
        try:
            v = fn(client, *a)
            log.append({"source": name, "outcome": "found" if v else "no result"})
            return v
        except AccessError as e:
            log.append({"source": name, "outcome": "access error", "detail": str(e)})
        except (KeyError, TypeError, ValueError, IndexError, AttributeError) as e:
            log.append({"source": name, "outcome": "access error", "detail": f"unreadable reply: {type(e).__name__}"})
        return None

    def failed():
        return [x for x in log if x["outcome"] == "access error"]

    # 1. identifiers
    doi_dead = False
    if ref.get("doi"):
        r = ask("crossref (DOI)", S.crossref_doi, ref["doi"])
        if not r:
            ra = ask("doi.org (agency)", S.registration_agency, ref["doi"])
            if ra and ra[0] == "DataCite":
                r = ask("datacite (DOI)", S.datacite_doi, ref["doi"])
            elif ra and ra[0] is None:
                doi_dead = True
                findings.append({"code": "DOI_NOT_REGISTERED", "severity": "critical", "detail": f"doi.org has no DOI {ref['doi']}",
                                 "evidence_url": ra[1]["url"], "accessed": ra[1]["accessed"]})
            elif ra and ra[0] != "Crossref":
                findings.append({"code": "DOI_OTHER_AGENCY", "severity": "info", "detail": f"DOI is registered with {ra[0]}; no adapter, open the DOI by hand"})
        if r:
            resolved.append(r)
    if ref.get("pmid"):
        r = ask("pubmed (PMID)", S.pubmed_id, ref["pmid"])
        resolved += [r] if r else []
    if ref.get("arxiv"):
        r = ask("arxiv (ID)", S.arxiv_id, ref["arxiv"]) or ask("datacite (arXiv DOI)", S.datacite_doi, "10.48550/arxiv." + ref["arxiv"].split("v")[0])
        resolved += [r] if r else []
    if ref.get("isbn") and not resolved:
        r = ask("openlibrary (ISBN)", S.openlibrary_isbn, ref["isbn"])
        resolved += [r] if r else []
    for m in manual:
        resolved.append({**S.rec(m.get("source", "manual"), {"url": m["evidence_url"], "accessed": m["accessed"]}), **m,
                         "doi": clean_doi(m.get("doi")), "family": "manual"})
        log.append({"source": m.get("source", "manual"), "outcome": "found (read by the assistant)"})

    scored = [(r, compare(ref, r)) for r in resolved]
    good = [x for x in scored if is_match(x[1])]
    # A record reached by its identifier is still the cited work when only a subtitle was added, so its notices count.
    # Authors and year have to pass the same test as for any match: a retraction must not vanish behind a second small
    # error. Keep the title mismatch for judge(). Search hits alone never get this exception.
    if not good:
        good = [(r, c) for r, c in scored if best_title(ref, r) in ("added_subtitle", "cut_record")
                and is_match([{**x, "result": "ok"} if x["field"] == "title" else x for x in c])]
    other = [x for x in scored if _r(x[1], "title") == "major"]

    # 2. search, when no identifier led to the cited work
    cands = []
    if not good and ref.get("title"):
        for name in use:
            if name == "europepmc" and ref.get("kind") not in ("article", "preprint"):
                continue
            if name == "doaj" and ref.get("kind") not in ("article", "proceedings"):
                continue
            if name == "openlibrary" and ref.get("kind") != "book":
                continue
            for r in ask(name + " (search)", SEARCH[name], ref) or []:
                cands.append((r, compare(ref, r)))
            if any(is_match(c) and all(x["result"] != "major" for x in c if x["field"] != "doi") for _, c in cands):
                break
    if any(r["source"] == "scispace" for r in leads):
        log.append({"source": "scispace (search by the assistant)", "outcome": "found"})
    if web_note:
        log.append({"source": "web (search by the assistant)", **web_note})
    if leads and not good and not any(is_match(c) for _, c in cands):
        for r in leads:
            cands.append((r, compare(ref, r)))
            # The index has no volume, pages or notices. Its DOI leads to the registry record, which does.
            full = ask(f"crossref (DOI from {r['source']})", S.crossref_doi, r["doi"]) if r["doi"] and is_match(cands[-1][1]) else None
            if full:
                cands.append((full, compare(ref, full)))
    # A web page can be about another work with the same title, so there the authors have to be on the page and agree.
    strong = [x for x in cands if is_match(x[1]) and (x[0]["source"] != "web" or _r(x[1], "authors") in ("ok", "minor"))]

    def rank(x):
        return (sum(c["result"] == "ok" for c in x[1]) - 2 * sum(c["result"] == "major" for c in x[1] if c["field"] != "doi")
                - 0.5 * sum(c["result"] == "minor" for c in x[1]))

    def out(status, chosen=None, conf="low", why="", extra=()):
        rec, cmp_ = chosen or (None, [])
        ev = [{"source": r["source"], "family": r["family"], "url": r["evidence_url"], "accessed": r["accessed"]}
              for r, c in ([chosen] if chosen else []) + [x for x in good + strong if chosen and x is not chosen and _same_work(x[0], rec)]]
        if status == "VERIFIED" and not (rec and ev and all(e["url"] and e["accessed"] for e in ev)):
            raise AssertionError("VERIFIED without evidence")  # invariant, covered by tests
        mism = [c for c in cmp_ if c["result"] in ("minor", "major")]
        rel = best_title(ref, rec) if _r(cmp_, "title") == "minor" else None
        if rel in ("added_subtitle", "cut_record"):
            detail = next(c["note"] for c in mism if c["field"] == "title")
            findings.append({"code": "UNCONFIRMED_SUBTITLE" if rel == "added_subtitle" else "RECORD_TITLE_CUT", "severity": "warning", "detail": detail})
        # The chosen record counts even when its title differs a little: its notices must not vanish. Other people's work does not.
        # With the same DOI and title it is the cited work, however damaged its author list is.
        sure = rec and _same_doi(ref, rec) and best_title(ref, rec) in ("exact", "subtitle", "truncated") and _r(cmp_, "title") != "major"
        # A nearly equal title at another volume and other pages may be a twin paper of the same authors.
        twin = rec and _r(cmp_, "title") == "minor" and _r(cmp_, "volume") == _r(cmp_, "pages") == "major"
        # The same goes for an article under a title in another language that only a search led to.
        translated = any(f["code"] == "TITLE_IN_OTHER_LANGUAGE" for f in findings)
        guess = rec and translated and not any(r is rec for r in resolved)
        same = ([rec] if rec and not (twin and not sure) and not guess and (sure or _r(cmp_, "authors") != "major" and _r(cmp_, "year") != "major") else []) + [r for r, c in good + strong if rec and r is not rec and _same_work(r, rec)]
        integ = integrity(same, sorted({r["source"] for r in same if r["source"] in ("crossref", "pubmed", "europepmc", "openalex")}))
        near = sorted((x for x in cands if not chosen or x is not chosen), key=lambda x: -similarity(ref.get("title") or "", x[0].get("title") or ""))
        # A notice of a record that may be the cited work is named, though it does not count as the integrity of this entry.
        maybe = []
        if status == "AMBIGUOUS" and not rec:
            maybe = [r for r, c in near if _r(c, "title") in ("ok", "minor") and _r(c, "authors") != "major"]
        elif rec and not any(r is rec for r in same) and (translated or _r(cmp_, "title") in ("ok", "minor")):
            maybe = [rec]
        seen = set()
        for r in maybe:
            mark, key = integrity([r], []), r.get("doi") or r["evidence_url"]
            if mark["status"] in ("RETRACTED", "EXPRESSION_OF_CONCERN") and key not in seen:
                seen.add(key)
                findings.append({"code": "CANDIDATE_HAS_NOTICE", "severity": "critical", "evidence_url": r["evidence_url"], "accessed": r["accessed"],
                                 "detail": f"a possible match is marked {mark['status']}: {r['title']}. It is not certain that this is the cited work"})
        return {"id": ref["id"], "label": ref.get("label"), "raw": ref["raw"],
                "cited": {"title": ref.get("title"), "first_author": (ref.get("authors") or [{}])[0].get("family"), "doi": ref.get("doi")}, "status": status, "confidence": conf, "reason": why,
                "record": rec, "comparison": cmp_, "mismatches": mism, "unchecked": _unchecked(cmp_), "unread": _unread(ref, cmp_), "findings": findings + list(extra), "evidence": ev,
                "independent_families": sorted({e["family"].replace("-derived", "") for e in ev}),
                "candidates": [{k: r.get(k) for k in ("title", "doi", "years", "container", "type", "source", "evidence_url", "accessed")}
                               for r, _ in near[:3] if similarity(ref.get("title") or "", r.get("title") or "") > 0.6 or same_words(ref.get("title"), r.get("title"))],
                "integrity": integ, "search_log": log, "parse_notes": ref.get("parse_notes", [])}

    def judge(chosen, via):
        bad = [c for c in chosen[1] if c["result"] in ("minor", "major")]
        if bad:
            sev = "major" if any(c["result"] == "major" for c in bad) else "minor"
            return out("METADATA_MISMATCH", chosen, "high" if sev == "major" else "medium",
                       f"The work exists ({via}), but these fields differ: " + ", ".join(c["field"] for c in bad))
        gaps, unread = _unchecked(chosen[1]), _unread(ref, chosen[1])
        compared = [c["field"] for c in chosen[1] if c["result"] == "ok"]
        if chosen[0]["source"] == "web":
            via = "on a web page that the assistant opened"
        return out("VERIFIED", chosen, "high" if len(compared) >= 5 and chosen[0]["source"] != "web" and not set(gaps + unread) & {"container", "volume", "pages", "bracket_title"} else "medium",
                   f"Found {via}; fields that agree: " + ", ".join(compared) + (". Not confirmed by the record: " + ", ".join(gaps) if gaps else "")
                   + (". Not checked, because no value could be read in the entry: " + ", ".join(unread) if unread else ""))

    if good:
        best = max(good, key=rank)
        if ref.get("doi") and other:
            findings.append({"code": "IDENTIFIERS_DISAGREE", "severity": "critical", "detail": "one identifier leads to another work"})
            return out("METADATA_MISMATCH", best, "high", "The cited work exists, but its identifiers lead to different works")
        if doi_dead:
            return out("METADATA_MISMATCH", best, "high", "The work exists, but the printed DOI is not registered")
        return judge(best, "by identifier" if best[0]["family"] != "manual" else "by the assistant at " + best[0]["evidence_url"])

    if other or (scored and not good):
        wrong = (other or scored)[0]
        if _r(wrong[1], "title") == "major" and _r(wrong[1], "year") == "ok" \
                and {_r(wrong[1], "pages"), _r(wrong[1], "volume")} & {"ok"} \
                and (_r(wrong[1], "authors") == "ok" or _r(wrong[1], "pages") == _r(wrong[1], "volume") and _names_in_other_script(ref, wrong[0])) and "major" not in (_r(wrong[1], "pages"), _r(wrong[1], "volume")) \
                and _other_language(ref.get("title"), wrong[0]["title"]):
            next(c for c in wrong[1] if c["field"] == "title")["note"] = "the two titles are in different languages, so one may be a translation"
            findings.append({"code": "TITLE_IN_OTHER_LANGUAGE", "severity": "warning", "detail": f"recorded title: {wrong[0]['title']}"})
            return out("METADATA_MISMATCH", wrong, "medium", ("Authors, year and volume or pages agree" if _r(wrong[1], "authors") == "ok" else "Year, volume and pages agree and the record has its authors in another script,")
                       + " but the title does not: the title languages differ, so it may be a translation. Check by hand")
        if _r(wrong[1], "authors") in ("ok", "minor") and _r(wrong[1], "year") in ("ok", "minor") and _is_volume_of(ref, wrong[0]):
            next(c for c in wrong[1] if c["field"] == "title")["note"] = "the record describes the whole set; the cited volume is in its contents"
            findings.append({"code": "RECORD_IS_A_SET", "severity": "warning", "detail": f"the catalogue lists the set under this ISBN: {wrong[0]['title']}"})
            return out("METADATA_MISMATCH", wrong, "medium", "The ISBN leads to the record of a multi-volume set that contains the cited volume. Check the title page")
        if _r(wrong[1], "title") == "minor":
            return out("METADATA_MISMATCH", wrong, "medium", "The identifier leads to a record whose title differs slightly or continues where the cited one stops")
        if _r(wrong[1], "title") in ("ok", "n/a"):
            if _r(wrong[1], "title") == "n/a":
                return out("AMBIGUOUS", wrong, "low", "The identifier resolves, but the cited title could not be read, so identity is not confirmed")
            return out("METADATA_MISMATCH", wrong, "medium", "The title agrees, but the author or year conflicts")
        findings.append({"code": "IDENTIFIER_POINTS_TO_OTHER_WORK", "severity": "critical",
                         "detail": f"{ref.get('doi') or ref.get('pmid') or ref.get('arxiv') or ref.get('isbn')} belongs to: {wrong[0]['title']}",
                         "evidence_url": wrong[0]["evidence_url"], "accessed": wrong[0]["accessed"]})
        if strong:
            return out("METADATA_MISMATCH", max(strong, key=rank), "high", "The cited work exists under another identifier; the printed one leads to a different work")
        return out("METADATA_MISMATCH", None, "high", "The identifier leads to a different work, and the cited title was not found"
                   + (" (some sources could not be reached)" if failed() else ""))

    if strong:
        works = []
        for x in sorted(strong, key=rank, reverse=True):
            if not any(_same_work(x[0], w[0]) for w in works):
                works.append(x)
        if len(works) > 1 and rank(works[0]) - rank(works[1]) < 1:
            return out("AMBIGUOUS", None, "low", f"{len(works)} records fit equally well (editions, versions or same-title works); an identifier is needed")
        if len(works) > 1:
            findings.append({"code": "OTHER_VERSION_EXISTS", "severity": "info", "detail": "; ".join(
                f"{w[0]['title']} ({(w[0]['years'] or ['?'])[0]}, {w[0]['type']}, {w[0]['doi'] or w[0]['evidence_url']})" for w in works[1:3])})
        if doi_dead:
            return out("METADATA_MISMATCH", works[0], "high", "The work exists, but the printed DOI is not registered")
        r = judge(works[0], "by title, author and year search")
        if not ref.get("doi") and works[0][0].get("doi"):
            r["findings"].append({"code": "DOI_AVAILABLE", "severity": "info", "detail": f"DOI on record: {works[0][0]['doi']}"})
        return r

    # 3. a journal page that shows the title in another language only
    for x in cands:
        if _translated(ref, *x):
            next(c for c in x[1] if c["field"] == "title")["note"] = "the two titles are in different languages, so one may be a translation"
            findings.append({"code": "TITLE_IN_OTHER_LANGUAGE", "severity": "warning", "detail": f"recorded title: {x[0]['title']}"})
            return out("METADATA_MISMATCH", x, "medium", "Journal, year, volume, pages and authors lead to this article, but its title is in another language and may be a translation. Check by hand")

    # 4. nothing certain
    near = [x for x in cands if _r(x[1], "title") == "minor" or (_r(x[1], "title") == "ok" and x not in strong)
            or (_r(x[1], "authors") in ("ok", "minor") and _r(x[1], "year") in ("ok", "minor") and same_words(ref.get("title"), x[0].get("title")))]
    if near:
        return out("AMBIGUOUS", None, "low", "Only near matches were found. Similar wording is a lead, not proof; compare the candidates by hand")
    asked = [x for x in log if x["source"] in {name + " (search)" for name in use}]
    answered = [x for x in asked if x["outcome"] != "access error"]
    if ref.get("kind") in HARD_TO_INDEX and answered:
        return out("UNVERIFIABLE", None, "low", f"No record found; a {ref['kind']} is often missing from these indexes. Check its repository or issuing body")
    if not ref.get("title"):
        return out("UNVERIFIABLE", None, "low", "No title could be read from this entry, so nothing was searched. Correct the parsed fields and run again")
    if len(answered) < 2 or not any("crossref" in x["source"] for x in answered):
        if len(answered) == len(asked):
            return out("UNVERIFIABLE", None, "low", "The search was limited to " + ", ".join(x["source"] for x in asked)
                       + ". NOT_FOUND needs Crossref and one other index")
        return out("ACCESS_ERROR", None, "low", "Too few sources could be reached to decide. This says nothing about the reference itself")
    if _indonesian(ref):
        if web_note and web_note.get("outcome") == "found":
            return out("UNVERIFIABLE", None, "low", "Not in the indexes, and the page that the assistant opened does not fit this entry. Compare them by hand")
        if web_note:
            return out("UNVERIFIABLE", None, "low", "Not in the indexes, and the assistant's web search found no page of this work. Older Indonesian journals are often not online")
        return out("UNVERIFIABLE", None, "low", "Not in the international indexes. Many Indonesian journals have no DOI: check GARUDA, SINTA or the journal's own site")
    return out("NOT_FOUND", None, "medium" if not failed() else "low", "No match in: " + ", ".join(x["source"] for x in answered)
               + ". Not found is not the same as fabricated" + ("; the printed DOI is not registered either" if doi_dead else ""))


def _same_work(a, b):
    if a.get("doi") and b.get("doi"):
        return a["doi"] == b["doi"]
    ya, yb = set(a.get("years") or []), set(b.get("years") or [])
    # Comparing two records is symmetric. Neither is the citation under review.
    return title_relation(a.get("title"), b.get("title")) in ("exact", "subtitle", "added_subtitle") and (not ya or not yb or bool(ya & yb)) \
        and ("preprint" in (a.get("type") or "")) == ("preprint" in (b.get("type") or ""))


_ID_WORDS = {"dan", "pada", "dengan", "untuk", "analisis", "pengaruh", "terhadap", "jurnal", "studi", "di", "dari", "yang", "berbasis", "penerapan"}


def _indonesian(ref):
    return len(_ID_WORDS & set(norm(f"{ref.get('title')} {ref.get('container')}").split())) >= 2 or "jurnal" in norm(ref["raw"]).split()
