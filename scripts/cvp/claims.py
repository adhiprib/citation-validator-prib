"""Gate for claim-support verdicts. The assistant reads and judges; this module refuses verdicts
that the recorded evidence cannot carry."""
import pathlib
import re
import unicodedata

from .common import CLAIM_STATUS, injection_flags


def _flat(s):
    s = unicodedata.normalize("NFKC", s).replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return " ".join(re.sub(r"[‐-―]", "-", re.sub(r"(\w)-\n(\w)", r"\1\2", s)).split()).lower()


def gate(row, results, base="."):
    """row: {claim, location, ref_id, proposed_status, reason, direct_quote?, evidence:{access, url, accessed, source_file, quote, page}}"""
    ev, why, warn = row.get("evidence") or {}, [], []
    want = row.get("proposed_status", "NOT_ASSESSED")
    if want not in CLAIM_STATUS:
        raise ValueError(f"unknown claim status: {want}")
    access = ev.get("access", "none")
    ref = next((r for r in results if r["id"] == row.get("ref_id")), None)
    status, src = want, ""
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
    if ref is None:
        status = "NOT_ASSESSED"
        why.append("the citation is not linked to a checked reference")
    elif ref["status"] in ("NOT_FOUND", "AMBIGUOUS", "UNVERIFIABLE", "ACCESS_ERROR") and status in ("SUPPORTED", "PARTIALLY_SUPPORTED"):
        why.append(f"note: the reference itself is {ref['status']}")
    if ref and ref["integrity"]["status"] in ("RETRACTED", "EXPRESSION_OF_CONCERN"):
        why.append(f"warning: the source is marked {ref['integrity']['status']}")
    dq = row.get("direct_quote")
    dqr = None
    if dq:
        dqr = "NOT_CHECKED" if not src else "FOUND" if _flat(dq) in src else "NOT_FOUND_IN_TEXT" if access == "fulltext" else "NOT_IN_ABSTRACT"
    return {**row, "status": status, "changed_by_gate": status != want, "gate_notes": why, "direct_quote_check": dqr,
            "confidence": "low" if status in ("INSUFFICIENT_EVIDENCE", "NOT_ASSESSED") else "medium" if access == "abstract" else "high",
            "confidence_reason": {"fulltext": "passage located in the full text", "abstract": "abstract only"}.get(access, "source text not read"),
            "source_warnings": warn}
