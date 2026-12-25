"""Gate for claim-support verdicts. The assistant reads and judges; this module refuses verdicts
that the recorded evidence cannot carry."""
import pathlib
import re
import unicodedata
from urllib.parse import unquote

from .common import CLAIM_STATUS, clean_doi, injection_flags, norm, norm_title


def _flat(s):
    s = unicodedata.normalize("NFKC", s).replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return " ".join(re.sub(r"[‐-―]", "-", re.sub(r"(\w)-\n(\w)", r"\1\2", s)).split()).lower()


HEAD = 3000  # characters: a title further down may only be an entry in that paper's own reference list


def _keys(text):
    """Identifiers inside a URL or DOI."""
    text = unquote(str(text or "")).lower()
    keys = {("arxiv", m) for m in re.findall(r"arxiv(?:\.org/(?:abs|pdf)/|[.:])(\d{4}\.\d{4,5})", text)}
    keys |= {("pmid", m) for m in re.findall(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)", text)}
    doi = clean_doi(text)
    return keys | ({("doi", doi)} if doi else set())


def source_identity(ref, ev, raw):
    """IDENTIFIER | TITLE_AND_AUTHOR | CONFLICT | UNCONFIRMED: is the text that was read the referenced work?"""
    rec, cited = ref.get("record") or {}, ref.get("cited") or {}
    known = _keys(rec.get("doi"))
    for e in ref.get("evidence") or []:
        known |= _keys(e["url"])
    got = _keys(ev.get("url"))
    # Publisher links may add "/full" or ".pdf" to the DOI.
    if known & got or any(k == "doi" and g == "doi" and re.match(re.escape(d) + r"(?:/(?:full|pdf|abstract|epdf|html)\b|\.pdf$)", h)
                          for k, d in known for g, h in got):
        return "IDENTIFIER"
    title = rec.get("title") or cited.get("title")
    people = rec.get("authors") or []
    first = (people[0].get("family") or people[0].get("given")) if people else cited.get("first_author")
    head = f" {norm(raw[:HEAD])} "
    if title and first and f" {norm_title(title)} " in head and f" {norm(first)} " in head:
        return "TITLE_AND_AUTHOR"
    return "CONFLICT" if any(k == "doi" for k, _ in got) and (known or cited.get("doi")) else "UNCONFIRMED"


def gate(row, results, base="."):
    """row: {claim, location, ref_id, proposed_status, reason, direct_quote?, evidence:{access, url, accessed, source_file, quote, page}}"""
    ev, why, warn = row.get("evidence") or {}, [], []
    want = row.get("proposed_status", "NOT_ASSESSED")
    if want not in CLAIM_STATUS:
        raise ValueError(f"unknown claim status: {want}")
    access = ev.get("access", "none")
    ref = next((r for r in results if r["id"] == row.get("ref_id")), None)
    status, src, raw = want, "", ""
    if access in ("fulltext", "abstract") and ev.get("source_file"):
        p = pathlib.Path(base) / ev["source_file"]
        if p.exists():
            raw = p.read_text(encoding="utf-8", errors="replace")
            src, warn = _flat(raw), injection_flags(raw, ev["source_file"])
        else:
            why.append("the stored source text is missing")
    quote_ok = bool(src and len(ev.get("quote") or "") >= 15 and _flat(ev["quote"]) in src)
    if want != "NOT_ASSESSED":
        if access not in ("fulltext", "abstract"):
            status = "INSUFFICIENT_EVIDENCE"
            why.append("only metadata or nothing was read; a title cannot support a claim")
        elif not src:
            status = "INSUFFICIENT_EVIDENCE"
            why.append("no source text was stored, so the verdict cannot be checked")
        elif want in ("SUPPORTED", "PARTIALLY_SUPPORTED", "CONTRADICTED") and not quote_ok:
            status = "INSUFFICIENT_EVIDENCE"
            why.append("the evidence passage does not occur word for word in the source text")
        elif want == "NOT_SUPPORTED" and access == "abstract":
            status = "INSUFFICIENT_EVIDENCE"
            why.append("silence in an abstract is not evidence; read the full text")
        elif not (ev.get("url") and ev.get("accessed")):
            status = "INSUFFICIENT_EVIDENCE"
            why.append("source URL or access date is missing")
    identity = source_identity(ref, ev, raw) if ref and src else "UNCONFIRMED"
    if ref and src and status not in ("INSUFFICIENT_EVIDENCE", "NOT_ASSESSED") and identity in ("CONFLICT", "UNCONFIRMED"):
        status = "INSUFFICIENT_EVIDENCE"
        why.append("the URL carries the DOI of another work" if identity == "CONFLICT" else
                   "nothing ties this text to the referenced work: use its DOI link, or store the text with its title and first author at the top")
    if ref is None:
        status = "NOT_ASSESSED"
        why.append("the citation is not linked to a checked reference")
    elif ref["status"] != "VERIFIED" and status not in ("INSUFFICIENT_EVIDENCE", "NOT_ASSESSED"):
        why.append(f"note: the reference itself is {ref['status']}")
    if ref and ref["integrity"]["status"] in ("RETRACTED", "EXPRESSION_OF_CONCERN"):
        why.append(f"warning: the source is marked {ref['integrity']['status']}")
    dq = row.get("direct_quote")
    dqr = None
    if dq:
        dqr = "NOT_CHECKED" if not src else "FOUND" if _flat(dq) in src else "NOT_FOUND_IN_TEXT" if access == "fulltext" else "NOT_IN_ABSTRACT"
    solid = access == "fulltext" and ref is not None and ref["status"] == "VERIFIED"
    return {**row, "status": status, "changed_by_gate": status != want, "gate_notes": why, "direct_quote_check": dqr,
            "confidence": "low" if status in ("INSUFFICIENT_EVIDENCE", "NOT_ASSESSED") else "high" if solid else "medium",
            "confidence_reason": {"fulltext": "full text read", "abstract": "abstract only"}.get(access, "source text not read")
            + "; the checks cover the passage and the source, not the meaning",
            "checks": {"passage": "NOT_CHECKED" if not src or not ev.get("quote") else "FOUND" if quote_ok else "NOT_FOUND", "source_identity": identity,
                       "meaning": "judged by the reader"},
            "source_warnings": warn}
