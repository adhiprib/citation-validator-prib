"""Records from a web search that the assistant ran. The script itself never searches the web.

An assistant can copy a field from the citation instead of the page, which would make any reference look right. So a field
counts only if it occurs in the stored page text, and a search engine's own result page is refused."""
import re
from urllib.parse import urlparse

from .common import clean_doi, fold, norm, norm_title
from .sources import rec

PAGE_KINDS = ("journal", "index", "repository", "publisher", "library", "official")
HEAD = 3000  # characters: a title further down may only be an entry in another paper's reference list
_ENGINES = re.compile(r"(?:^|\.)(?:google\.[a-z.]+|bing\.com|duckduckgo\.com|yahoo\.com|yandex\.[a-z]+|baidu\.com|ecosia\.org|startpage\.com|brave\.com"
                      r"|perplexity\.ai|chatgpt\.com|openai\.com|claude\.ai)$")
# From here on the page lists other works.
_LIST = re.compile(r"^\W*(?:\d+\W+)?(?:daftar pustaka|daftar rujukan|daftar referensi|referensi|rujukan|references?|reference list|bibliography|(?:works|literature) cited)(?:\W*(?:\d+\W*)?$|\s*(?:[(\[]\d+[)\]]\s*)?:)", re.I | re.M)
# What stands before a title on the same line when the title is only cited: "(2019). ", "Lestari D. ", ", “".
_CITED = re.compile(r"(?:(?:1[6-9]|20)\d{2}[a-z]?\)?[.,:;]\s*[“\"'‘]?|[^\W\d_]{2,} [^\W\d_]{1,3}\.\s*|[.,]\s*[“\"‘])$")
# Lines before a title that stands on a line of its own: "[3] Santoso, B., & Lestari, D. (2019)." or "3. Santoso B, Lestari D."
_CITED_ABOVE = re.compile(r"^\W*(?:\d+\W+)?(?:(?=[^\d\n]*(?:,| & | and | dan | et al|dkk|\b[^\W\d_]\.))[^\d\n]{2,}(?:\((?:1[6-9]|20)\d{2}[a-z]?\)|(?<=\. )(?:1[6-9]|20)\d{2}[a-z]?)[.,:;]|(?:[^\W\d_][\w'’-]+ (?:[^\W\d_][\w'’-]+ )?[^\W\d_]{1,3}(?:[,.] ?|$)){1,30}|[^\d\n]{2,},(?=\s*[“\"'‘]))\s*[“\"'‘]?$")
BEFORE, AFTER = 400, 1500  # characters around the title in which its authors have to stand


def _squash(text):
    return norm(text).replace(" ", "")


def _is_citation(text, at, families):
    """True when the title at this place follows the authors or the year of a reference entry, on the same line or on up to three lines above."""
    lines = text[:at].split("\n")
    if _CITED.search(lines[-1]):
        return True
    if families:  # one of the authors, then the year or a full stop, then the title: "Lestari, D (2019) ", "Santoso & Lestari. "
        name = r"\b(?:" + "|".join(map(re.escape, families)) + r")\b"
        if re.search(name + r"[^\d\n]{0,60}\n?[^\d\n]{0,20}\b(?:1[6-9]|20)\d{2}[a-z]?\b[\W_]*$", text[:at]) or re.search(name + r"\s*[.,:;]\s*[“\"'‘]?$", lines[-1]):
            return True
    above, tail = [x.strip() for x in lines[:-1] if x.strip()][-3:], lines[-1].strip()
    return any(_CITED_ABOVE.search(" ".join(filter(None, [*above[-n:], tail]))) for n in range(1, len(above) + 1))


def _near_title(text, title, families=()):
    """The text around the title, or None when the page only cites the work. title: squashed."""
    spots = list(re.finditer(r"[\W_]*".join(map(re.escape, title)), text))
    if all(_is_citation(text, m.start(), families) for m in spots):
        return None
    return " \n ".join(text[max(0, m.start() - BEFORE):m.end() + AFTER] for m in spots)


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
    listed = _LIST.search(head)
    head = head[:listed.start()] if listed else head
    flat, words = _squash(head), f" {norm(head)} "
    title = _squash(norm_title(item["title"]))
    if len(title) < 10 or title not in flat:  # spaces are ignored: text from a PDF often has "biofi lter"
        return None, ["the title does not occur in the stored page text"]
    families = [f for f in (fold(a.get("family") or a.get("given")).strip() for a in item.get("authors") or []) if len(f) > 1]
    near = _near_title(fold(head), title, families)
    if near is None:
        return None, ["the page only cites this title; open the page of the work itself"]
    near_flat, near_words = _squash(near), set(norm(near).split())
    dropped = []

    def keep(field, value, there):
        if value in (None, "", []) or there:
            return value or None
        dropped.append(field)
        return None

    def number(v):
        return f" {norm(v)} " in words

    people = [a for a in item.get("authors") or [] if a.get("family") or a.get("given")]

    def named(a):
        """The name stands near the title. Short names such as Li have to be whole words; a lone initial proves nothing."""
        parts = norm(a.get("family") or a.get("given")).split()
        parts = [w for w in parts if len(w) > 1] or parts
        return bool(parts) and all(w in near_words if len(w) < 4 else w in near_flat for w in parts)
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

