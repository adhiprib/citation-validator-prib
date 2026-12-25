"""Shared vocabulary and normalisation. Normalised strings are for comparison only;
the original text is always kept next to them."""
import difflib
import html
import re
import unicodedata

BIB_STATUS = ("VERIFIED", "METADATA_MISMATCH", "AMBIGUOUS", "NOT_FOUND", "UNVERIFIABLE", "ACCESS_ERROR")
INTEGRITY_STATUS = ("RETRACTED", "CORRECTED", "EXPRESSION_OF_CONCERN", "NO_NOTICE_FOUND", "UNKNOWN")
CLAIM_STATUS = ("SUPPORTED", "PARTIALLY_SUPPORTED", "CONTRADICTED", "NOT_SUPPORTED",
                "INSUFFICIENT_EVIDENCE", "NOT_ASSESSED")

_SPECIAL = str.maketrans({"ø": "o", "ł": "l", "đ": "d", "ð": "d", "þ": "th", "ß": "ss", "æ": "ae",
                          "œ": "oe", "ı": "i", "’": "'", "‘": "'", "`": "'"})
_NOTICE_PREFIX = re.compile(r"^\s*(retracted(\s+article)?|withdrawn|expression of concern)\s*[:\-–]\s*", re.I)


def norm(text):
    """Lower-case, accent-free, punctuation-free form of a string."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(text or "")))
    text = unicodedata.normalize("NFKD", text.lower().translate(_SPECIAL))
    text = "".join(c for c in text if not unicodedata.combining(c)).replace("'", "")
    return " ".join(re.sub(r"[^\w]+", " ", text).replace("_", " ").split())


def norm_title(text):
    return norm(_NOTICE_PREFIX.sub("", html.unescape(re.sub(r"<[^>]+>", " ", str(text or "")))))


def similarity(a, b):
    a, b = norm_title(a), norm_title(b)
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0.0


def title_relation(cited, recorded):
    """exact | subtitle | similar | different. Only exact and subtitle count as the same title."""
    a, b = norm_title(cited), norm_title(recorded)
    if not a or not b:
        return "unknown"
    if a == b or a.replace(" ", "") == b.replace(" ", ""):
        return "exact"
    short, long_, long_raw = (a, b, recorded) if len(a) < len(b) else (b, a, cited)
    if long_.startswith(short + " ") and len(short.split()) >= 3:
        # The longer title may only add a subtitle: the cut has to fall on a separator.
        long_raw = _NOTICE_PREFIX.sub("", str(long_raw))
        for m in re.finditer(r"[:.?!—–]|\s-\s", long_raw):
            if norm_title(long_raw[:m.start()]) == short:
                return "subtitle"
    return "similar" if similarity(a, b) >= 0.90 else "different"


def clean_doi(text):
    """Return a bare lower-case DOI, or None."""
    m = re.search(r"10\.\d{4,9}/[^\s\"<>“”]+", str(text or ""))
    if not m:
        return None
    doi = m.group(0)
    while doi:
        if doi[-1] in ".,;:'*_":
            doi = doi[:-1]
        elif doi[-1] in ")]}" and doi.count(doi[-1]) > doi.count({")": "(", "]": "[", "}": "{"}[doi[-1]]):
            doi = doi[:-1]
        else:
            break
    return doi.lower()


def pages_norm(text):
    p = re.sub(r"\s+", "", str(text or "")).replace("–", "-").replace("—", "-").replace("--", "-").lower()
    m = re.fullmatch(r"(\d+)-(\d+)", p)
    if m and len(m[2]) < len(m[1]):
        p = f"{m[1]}-{m[1][:len(m[1]) - len(m[2])]}{m[2]}"
    return p


_STOP = {"of", "the", "and", "in", "for", "on", "a", "an", "de", "la", "dan", "und", "et"}


def journal_match(a, b):
    """Equal, or one is a plausible abbreviation of the other."""
    ta = [t for t in norm(a).split() if t not in _STOP]
    tb = [t for t in norm(b).split() if t not in _STOP]
    if not ta or not tb:
        return None
    if ta == tb:
        return True
    short, long_ = (ta, tb) if len("".join(ta)) < len("".join(tb)) else (tb, ta)
    if len(short) == 1 and len(long_) > 1 and short[0] == "".join(t[0] for t in long_):
        return True
    i = 0
    for tok in short:
        while i < len(long_) and not _abbr(tok, long_[i]):
            i += 1
        if i == len(long_):
            return False
        i += 1
    # An abbreviation covers every significant word; dropping words makes another journal.
    return len(short) == len(long_)


def _abbr(tok, word):
    if word.startswith(tok):
        return True
    # contractions such as "natl" for "national"
    it = iter(word)
    return len(tok) >= 3 and tok[0] == word[0] and tok[-1] == word[-1] and all(c in it for c in tok)


def name_tokens(name):
    """All tokens of a person's name; umlauts also in their ae/oe/ue spelling."""
    raw = name if isinstance(name, str) else " ".join(filter(None, (name.get("family"), name.get("given"))))
    out = set(norm(raw).split())
    low = raw.lower()
    if re.search("[äöü]", low):
        out |= set(norm(low.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")).split())
    return out


def same_person(cited, recorded):
    """match | order | no. Many Indonesian names have no family name, so indexes split them
    differently; a shared full token in another position is reported as 'order'."""
    fam_c, fam_r = (cited.get("family") or ""), (recorded.get("family") or recorded.get("given") or "")
    if norm(fam_c) and (norm(fam_c) == norm(fam_r) or norm(fam_c).replace(" ", "") == norm(fam_r).replace(" ", "")):
        return "match"
    a = {t for t in name_tokens({"family": fam_c}) if len(t) > 2}
    if a & {t for t in name_tokens({"family": fam_r}) if len(t) > 2}:
        return "match"
    b = {t for t in name_tokens(recorded) if len(t) > 2}
    full = {t for t in name_tokens(cited) if len(t) > 2}
    return "order" if full & b else "no"


INJECTION = re.compile(
    r"(ignore|disregard|forget)\s+(all\s+|any\s+)?(the\s+)?(previous|prior|above|earlier)\s+(instruction|prompt|rule)s?"
    r"|abaikan\s+(semua\s+)?(instruksi|perintah|aturan)"
    r"|(mark|label|report|tandai|laporkan)\b.{0,40}\b(as|sebagai)\s+(verified|supported|valid)"
    r"|you\s+are\s+now\s+|system\s+prompt|do\s+not\s+(tell|inform)\s+the\s+user", re.I)


def injection_flags(text, where):
    return [{"where": where, "text": " ".join(text[max(0, m.start() - 30):m.end() + 60].split())}
            for m in INJECTION.finditer(text or "")][:20]
