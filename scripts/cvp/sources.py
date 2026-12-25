"""Adapters. Each turns one service's reply into the same record shape and keeps the evidence URL."""
import os
import re
import xml.etree.ElementTree as ET
from urllib.parse import quote, urlencode

from .common import clean_doi
from .net import AccessError

# Aggregators re-use Crossref data, so agreement between them is not independent confirmation.
FAMILY = {"crossref": "crossref", "openalex": "crossref-derived", "semanticscholar": "crossref-derived",
          "datacite": "datacite", "pubmed": "nlm", "europepmc": "nlm", "arxiv": "arxiv",
          "openlibrary": "library-catalogue", "scispace": "crossref-derived", "doaj": "doaj", "web": "web"}


def rec(source, entry, **kw):
    base = dict(source=source, family=FAMILY.get(source, source), evidence_url=entry["url"], accessed=entry["accessed"],
                doi=None, title=None, alt_titles=[], authors=[], years=[], container=[], volume=None, issue=None,
                pages=None, type=None, isbn=[], publisher=None, notices=[], retracted=None, relations={})
    base.update(kw)
    return base


def _person(full):
    parts = str(full or "").split()
    return {"family": parts[-1] if parts else "", "given": " ".join(parts[:-1])}


def _json(e):
    if not isinstance(e["body"], (dict, list)):
        raise AccessError(f"unexpected non-JSON reply from {e['url'].split('/')[2]}")
    return e["body"]


# -- SciSpace: read by the assistant through the official connector, never called from here ---------
def scispace_record(item):
    """One reply of the connector's `fetch` tool, stored unchanged as {"ref_id", "accessed", "paper"}."""
    p = item["paper"]
    m = p.get("metadata") or {}
    names = [n for n in m.get("authors") or [] if n]
    # The index repeats an author for each affiliation.
    names = [n for i, n in enumerate(names) if n not in names[:i]]
    kind = str(m.get("publication_type") or "").lower().replace(" ", "-")
    return rec("scispace", {"url": p["url"].split("?")[0], "accessed": item["accessed"]}, title=p["title"], doi=clean_doi(m.get("doi")),
               authors=[_person(n) for n in names], years=[int(m["year"])] if m.get("year") else [], container=[m["venue"]] if m.get("venue") else [],
               publisher=m.get("publisher"), type=kind if kind == "journal-article" else None)


# -- Crossref ---------------------------------------------------------------
def _crossref_record(m, e):
    years = []
    for k in ("issued", "published-print", "published-online", "published"):
        dp = (m.get(k) or {}).get("date-parts") or [[None]]
        if dp[0] and dp[0][0] and dp[0][0] not in years:
            years.append(dp[0][0])
    notices = [{"type": u.get("type"), "doi": u.get("DOI"), "reported_by": u.get("source"),
                "date": "-".join(f"{x:02d}" for x in ((u.get("updated") or {}).get("date-parts") or [[]])[0])}
               for u in m.get("updated-by") or []]
    title = (m.get("title") or [None])[0]
    rels = {k: [r.get("id") for r in v] for k, v in (m.get("relation") or {}).items()
            if k in ("is-preprint-of", "has-preprint", "is-version-of", "has-version")}
    authors = [{"family": a.get("family") or a.get("name") or "", "given": a.get("given") or ""}
               for a in m.get("author") or m.get("editor") or []]
    r = rec("crossref", e, doi=(m.get("DOI") or "").lower() or None, title=title,
            alt_titles=(m.get("original-title") or []) + (m.get("title") or [])[1:]
            + [f"{title}: {s}" for s in m.get("subtitle") or [] if title],
            authors=authors, years=years, container=(m.get("container-title") or []) + (m.get("short-container-title") or []),
            volume=m.get("volume"), issue=m.get("issue"), pages=m.get("page") or m.get("article-number"),
            type=m.get("type"), isbn=m.get("ISBN") or [], publisher=m.get("publisher"), notices=notices, relations=rels)
    r["evidence_url"] = "https://api.crossref.org/works/" + quote(r["doi"] or "", safe="/")
    r["retrieved_from"] = e["url"]
    return r


def crossref_doi(c, doi):
    e = c.get("https://api.crossref.org/works/" + quote(doi, safe="/"))
    return _crossref_record(_json(e)["message"], e) if e["status"] == 200 else None


# The searches below need a parsed title. Raw entry text is never sent: it may hold notes or a badly split manuscript.
def crossref_search(c, ref):
    first = (ref.get("authors") or [{}])[0].get("family") or ""
    q = " ".join(filter(None, [ref["title"][:300], first if len(first) <= 60 else "",
                               str(ref.get("year") or "")]))
    e = c.get("https://api.crossref.org/works?" + urlencode({"query.bibliographic": q, "rows": 20}))
    return [_crossref_record(m, e) for m in _json(e)["message"].get("items", [])]


def registration_agency(c, doi):
    """'Crossref', 'DataCite', ..., or None when the DOI system says the DOI does not exist."""
    e = c.get("https://doi.org/ra/" + quote(doi, safe="/"))
    row = _json(e)[0]
    if row.get("RA"):
        return row["RA"], e
    if "not exist" in str(row.get("status", "")).lower() or "invalid" in str(row.get("status", "")).lower():
        return None, e
    raise AccessError("doi.org: registration agency unclear")


# -- DataCite ---------------------------------------------------------------
def datacite_doi(c, doi):
    e = c.get("https://api.datacite.org/dois/" + quote(doi, safe="/"))
    if e["status"] == 404:
        return None
    a = _json(e)["data"]["attributes"]
    cont = (a.get("container") or {})
    people = [{"family": p["familyName"], "given": p.get("givenName") or ""} if p.get("familyName")
              else ({"family": p["name"].split(",")[0], "given": p["name"].split(",", 1)[1].strip()}
                    if "," in p.get("name", "") else _person(p.get("name")))
              for p in a.get("creators") or []]
    titles = [t.get("title") for t in a.get("titles") or []]
    return rec("datacite", e, doi=(a.get("doi") or doi).lower(), title=(titles or [None])[0], alt_titles=titles[1:],
               authors=people, years=[int(a["publicationYear"])] if a.get("publicationYear") else [],
               container=[cont["title"]] if cont.get("title") else [], volume=cont.get("volume"), issue=cont.get("issue"),
               type=((a.get("types") or {}).get("resourceTypeGeneral") or "").lower() or None, publisher=a.get("publisher")
               if isinstance(a.get("publisher"), str) else (a.get("publisher") or {}).get("name"))


# -- OpenAlex ---------------------------------------------------------------
def _openalex_record(w, e):
    b, loc = w.get("biblio") or {}, ((w.get("primary_location") or {}).get("source") or {})
    # HAL or arXiv as source holds a copy. It is not the journal, so there is no container to compare.
    pages = "-".join(dict.fromkeys(filter(None, (b.get("first_page"), b.get("last_page"))))) or None
    return rec("openalex", e, doi=clean_doi(w.get("doi")), title=w.get("title") or w.get("display_name"),
               authors=[_person((a.get("author") or {}).get("display_name")) for a in w.get("authorships") or []],
               years=[w["publication_year"]] if w.get("publication_year") else [],
               container=[loc["display_name"]] if loc.get("display_name") and loc.get("type") != "repository" else [], volume=b.get("volume"),
               issue=b.get("issue"), pages=pages, type=w.get("type"), retracted=w.get("is_retracted"),
               evidence_url=w.get("id") or e["url"])


def openalex_search(c, ref):
    key = os.environ.get("OPENALEX_API_KEY")
    e = c.get("https://api.openalex.org/works?" + urlencode({"search": ref["title"][:300], "per-page": 5}),
              secret_params={"api_key": key} if key else None)
    return [_openalex_record(w, e) for w in _json(e).get("results", [])]


# -- Europe PMC and PubMed ----------------------------------------------------
def _epmc_record(r, e):
    j = r.get("journalInfo") or {}
    people = [{"family": a.get("lastName") or a.get("fullName") or "", "given": a.get("initials") or ""}
              for a in (r.get("authorList") or {}).get("author", [])]
    types = [t.lower() for t in (r.get("pubTypeList") or {}).get("pubType", [])]
    return rec("europepmc", e, doi=clean_doi(r.get("doi")), title=(r.get("title") or "").rstrip("."), authors=people,
               years=[int(r["pubYear"])] if str(r.get("pubYear", "")).isdigit() else [],
               container=list(filter(None, [(j.get("journal") or {}).get("title"),
                                            (j.get("journal") or {}).get("isoabbreviation")])),
               volume=j.get("volume"), issue=j.get("issue"), pages=r.get("pageInfo"),
               type="preprint" if r.get("source") == "PPR" else "journal-article",
               retracted=True if "retracted publication" in types else None,
               evidence_url=f"https://europepmc.org/article/{r.get('source')}/{r.get('id')}")


def europepmc_search(c, ref):
    q = 'TITLE:"%s"' % re.sub(r'["\\]', " ", ref["title"][:300])
    e = c.get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" +
              urlencode({"query": q, "format": "json", "resultType": "core", "pageSize": 25}))
    return [_epmc_record(r, e) for r in (_json(e).get("resultList") or {}).get("result", [])]


def pubmed_id(c, pmid):
    key = os.environ.get("NCBI_API_KEY")
    e = c.get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?" +
              urlencode({"db": "pubmed", "id": pmid, "retmode": "json"}), secret_params={"api_key": key} if key else None)
    r = (_json(e).get("result") or {}).get(str(pmid))
    if not r or r.get("error"):
        return None
    doi = next((i["value"] for i in r.get("articleids", []) if i.get("idtype") == "doi"), None)
    people = []
    for a in r.get("authors", []):
        fam, _, ini = a["name"].rpartition(" ")
        people.append({"family": fam or ini, "given": ini if fam else ""})
    year = re.match(r"\d{4}", r.get("pubdate") or "")
    epub = re.match(r"\d{4}", r.get("epubdate") or "")
    return rec("pubmed", e, doi=clean_doi(doi), title=(r.get("title") or "").rstrip("."), authors=people,
               years=sorted({int(y.group()) for y in (year, epub) if y}),
               container=list(filter(None, [r.get("fulljournalname"), r.get("source")])), volume=r.get("volume"),
               issue=r.get("issue"), pages=r.get("pages"), type="journal-article",
               retracted=True if "Retracted Publication" in r.get("pubtype", []) else None,
               evidence_url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/")


# -- Semantic Scholar ---------------------------------------------------------
def s2_search(c, ref):
    key = os.environ.get("S2_API_KEY")
    e = c.get("https://api.semanticscholar.org/graph/v1/paper/search?" + urlencode(
        {"query": ref["title"][:300], "limit": 5, "fields": "title,year,venue,externalIds,authors,journal,url"}),
        secret_headers={"x-api-key": key} if key else None)
    out = []
    for p in _json(e).get("data") or []:
        j = p.get("journal") or {}
        out.append(rec("semanticscholar", e, doi=clean_doi((p.get("externalIds") or {}).get("DOI")), title=p.get("title"),
                       authors=[_person(a.get("name")) for a in p.get("authors") or []],
                       years=[p["year"]] if p.get("year") else [], container=list(filter(None, [j.get("name"), p.get("venue")])),
                       volume=(j.get("volume") or "").strip() or None, pages=(j.get("pages") or "").strip() or None,
                       evidence_url=p.get("url") or e["url"]))
    return out


# -- DOAJ: open-access journals, many of them Indonesian and without DOIs. Metadata come from the publishers. -----------
def doaj_search(c, ref):
    # Plain words, all required. Words with an apostrophe are left out because indexes split them differently.
    words = [w for w in re.findall(r"[\w'’`]+", ref["title"][:300].lower()) if not re.search(r"['’`_]", w)]
    if not words:
        return []
    e = c.get("https://doaj.org/api/search/articles/" + quote("bibjson.title:(" + " ".join(words) + ")", safe="") + "?pageSize=5")
    out = []
    for a in (_json(e).get("results") or []) if e["status"] == 200 else []:
        b = a["bibjson"]
        j = b.get("journal") or {}
        pages = "-".join(str(p).strip() for p in (b.get("start_page"), b.get("end_page")) if str(p or "").strip())
        out.append(rec("doaj", e, title=b.get("title"), doi=clean_doi(next((i.get("id") for i in b.get("identifier") or [] if str(i.get("type")).lower() == "doi"), None)),
                       authors=[_person(p.get("name")) for p in b.get("author") or []],
                       years=[int(b["year"])] if str(b.get("year") or "").isdigit() else [], container=[j["title"]] if j.get("title") else [],
                       volume=j.get("volume"), issue=j.get("number"), pages=pages or None, publisher=j.get("publisher"), type="journal-article",
                       evidence_url="https://doaj.org/article/" + a["id"]))
        out[-1]["retrieved_from"] = e["url"]
    return out


# -- arXiv --------------------------------------------------------------------
def arxiv_id(c, aid):
    e = c.get("https://export.arxiv.org/api/query?" + urlencode({"id_list": re.sub(r"v\d+$", "", aid)}))
    text = e["body"] if isinstance(e["body"], str) else ""
    if not text or "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise AccessError("export.arxiv.org: unexpected reply")
    ns = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}
    en = ET.fromstring(text).find("a:entry", ns)
    if en is None or en.find("a:published", ns) is None:
        return None
    doi = en.findtext("x:doi", None, ns)
    years = {int(en.findtext(t, "0", ns)[:4]) for t in ("a:published", "a:updated")} - {0}
    return rec("arxiv", e, title=" ".join(en.findtext("a:title", "", ns).split()),
               authors=[_person(a.findtext("a:name", "", ns)) for a in en.findall("a:author", ns)], years=sorted(years),
               container=["arXiv"], type="preprint", relations={"is-preprint-of": [doi]} if doi else {},
               evidence_url=f"https://arxiv.org/abs/{aid}")


# -- Open Library ---------------------------------------------------------------
def openlibrary_isbn(c, isbn):
    e = c.get("https://openlibrary.org/api/books?" + urlencode({"bibkeys": "ISBN:" + isbn, "format": "json", "jscmd": "data"}))
    b = _json(e).get("ISBN:" + isbn)
    if not b:
        return None
    y = re.search(r"\d{4}", b.get("publish_date") or "")
    title = b.get("title")
    return rec("openlibrary", e, title=title, alt_titles=[f"{title}: {b['subtitle']}"] if b.get("subtitle") else [],
               authors=[_person(a.get("name")) for a in b.get("authors") or []], years=[int(y.group())] if y else [],
               parts=[t["title"] for t in b.get("table_of_contents") or [] if isinstance(t, dict) and t.get("title")],
               type="book", isbn=[isbn], publisher=", ".join(p["name"] for p in b.get("publishers") or []),
               evidence_url=b.get("url") or e["url"])


def openlibrary_search(c, ref):
    a = (ref.get("authors") or [{}])[0].get("family")
    e = c.get("https://openlibrary.org/search.json?" + urlencode(
        {"title": ref["title"][:200], **({"author": a} if a else {}), "limit": 5,
         "fields": "key,title,subtitle,author_name,publish_year,publisher,isbn"}))
    return [rec("openlibrary", e, title=d.get("title"),
                alt_titles=[f"{d['title']}: {d['subtitle']}"] if d.get("subtitle") else [],
                authors=[_person(n) for n in d.get("author_name") or []], years=sorted(d.get("publish_year") or []),
                type="book", isbn=(d.get("isbn") or [])[:10], evidence_url="https://openlibrary.org" + d["key"])
            for d in _json(e).get("docs", [])]
