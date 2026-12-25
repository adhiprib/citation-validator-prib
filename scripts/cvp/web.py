"""Records from a web search that the assistant ran. The script itself never searches the web.

An assistant can copy a field from the citation instead of the page, which would make any reference look right. So a field
counts only if it occurs in the stored page text, and a search engine's own result page is refused."""
import re
from urllib.parse import urlparse

from .common import clean_doi, norm, norm_title
from .sources import rec

PAGE_KINDS = ("journal", "index", "repository", "publisher", "library", "official")
HEAD = 3000  # characters: a title further down may only be an entry in another paper's reference list
_ENGINES = re.compile(r"(?:^|\.)(?:google\.[a-z.]+|bing\.com|duckduckgo\.com|yahoo\.com|yandex\.[a-z]+|baidu\.com|ecosia\.org|startpage\.com|brave\.com"
                      r"|perplexity\.ai|chatgpt\.com|openai\.com|claude\.ai)$")


def _squash(text):
    return norm(text).replace(" ", "")


def web_record(item):
    """Return (record or None, notes). Raises ValueError when the item is malformed.
    item: {"ref_id", "evidence_url", "accessed", "page_kind", "page_text", "title", "authors", "years", ...}"""
    url = str(item.get("evidence_url") or "")
    host = (urlparse(url).hostname or "").lower()
    if not (url.startswith("https://") or url.startswith("http://")) or not item.get("accessed") or not item.get("title") or not item.get("page_text"):
        raise ValueError("each web record needs ref_id, evidence_url, accessed, page_kind, page_text and title")
    if item.get("page_kind") not in PAGE_KINDS:
        raise ValueError("page_kind must be one of: " + ", ".join(PAGE_KINDS))
    if _ENGINES.search(host):
        return None, [f"{host} is a search engine or an assistant, not a source; open the page it lists"]
    head = str(item["page_text"])[:HEAD]
    flat, words = _squash(head), f" {norm(head)} "
    title = _squash(norm_title(item["title"]))
    if len(title) < 10 or title not in flat:  # spaces are ignored: text from a PDF often has "biofi lter"
        return None, ["the title does not occur in the stored page text"]
    dropped = []

    def keep(field, value, there):
        if value in (None, "", []) or there:
            return value or None
        dropped.append(field)
        return None

    def number(v):
        return f" {norm(v)} " in words

    people = [a for a in item.get("authors") or [] if a.get("family") or a.get("given")]
    named = lambda a: all(len(w) < 3 or w in flat for w in norm(a.get("family") or a.get("given")).split())
    authors = [{"family": a.get("family") or "", "given": a.get("given") or ""} for a in people if named(a)]
    if len(authors) < len(people):
        dropped.append("authors")
    years = [int(y) for y in item.get("years") or [] if number(y)]
    if len(years) < len(item.get("years") or []):
        dropped.append("years")
    names = [c for c in item.get("container") or [] if _squash(c) and _squash(c) in flat]
    if len(names) < len(item.get("container") or []):
        dropped.append("container")
    pages, doi = str(item.get("pages") or ""), clean_doi(item.get("doi"))
    r = rec("web", {"url": url, "accessed": item["accessed"]}, title=item["title"], authors=authors, years=years, container=names,
            volume=keep("volume", item.get("volume"), number(item.get("volume"))), issue=keep("issue", item.get("issue"), number(item.get("issue"))),
            pages=keep("pages", pages, all(number(p) for p in re.split(r"\s*[-–—]+\s*", pages) if p)),
            doi=keep("doi", doi, doi and doi in head.lower()), publisher=None)
    r["page_kind"] = item["page_kind"]
    return r, ["not in the stored page text, so left out: " + ", ".join(dropped)] if dropped else []

