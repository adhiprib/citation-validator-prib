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
_NOTICE_PREFIX = re.compile(r"^\s*(?:(?:retracted(?:\s+article)?|withdrawn|expression of concern)\s*[:\-–]|\[(?:retracted(?:\s+article)?|withdrawn)\])\s*", re.I)


def fold(text):
    """Lower-case, accent-free form that keeps punctuation and line ends."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(text or "")))
    text = unicodedata.normalize("NFKD", text.lower().translate(_SPECIAL))
    return "".join(c for c in text if not unicodedata.combining(c))


def norm(text):
    """Lower-case, accent-free, punctuation-free form of a string."""
    text = fold(text).replace("'", "")
    return " ".join(re.sub(r"[^\w]+", " ", text).replace("_", " ").split())


def norm_title(text):
    return norm(_NOTICE_PREFIX.sub("", html.unescape(re.sub(r"<[^>]+>", " ", str(text or "")))))


_WORDS = {
    "id": "dan pada dengan untuk analisis pengaruh terhadap studi di dari yang berbasis penerapan dalam sebagai oleh antara menggunakan sistem uji kajian "
          "perbandingan hubungan tentang secara",
    "en": "the of and in for on with by to from using analysis study effect based between under an at as its comparison evaluation",
    "de": "der die das und von für mit eine einer zur zum im bei auf den des", "fr": "le la les des et une du pour dans sur avec par au aux",
    "es": "el los las de del en para con por una y la", "pt": "o os as da do das dos em para com por uma e na no"}
_WORDS = {k: set(v.split()) for k, v in _WORDS.items()}
FUNCTION_WORDS = set().union(*_WORDS.values()) - {"analisis", "studi", "analysis", "study", "effect", "pengaruh", "sistem", "uji", "comparison", "evaluation", "perbandingan"}
_AFFIX_ID = re.compile(r"(?:pe[nmrl]\w{3,}an|ke\w{4,}an|me\w{4,}kan|di\w{3,}kan|\w{4,}asi|\w{4,}nya)")
_AFFIX_EN = re.compile(r"\w{3,}(?:tion|tions|ment|ing|ness|ity|ical)")


def other_script(text):
    letters = [c for c in str(text or "") if c.isalpha()]
    return bool(letters) and sum("LATIN" not in unicodedata.name(c, "") for c in letters) > len(letters) / 2


def language(title):
    """A rough guess (id, en, de, fr, es, pt, or 'other script'), or None when it is not clear. Used only for a hint."""
    raw = unicodedata.normalize("NFC", str(title or "")).lower()
    if other_script(raw):
        return "other script"
    words = re.findall(r"[^\W\d_]+", raw)
    score = {k: sum(w in v for w in words) for k, v in _WORDS.items()}
    score["id"] += sum(bool(_AFFIX_ID.fullmatch(w)) for w in words)
    score["en"] += sum(bool(_AFFIX_EN.fullmatch(w)) for w in words)
    top, second = sorted(score.values(), reverse=True)[:2]
    return max(score, key=score.get) if top > second else None


def title_parts(title):
    """'Judul Indonesia = English title' -> both titles, only when they are in two languages."""
    parts = [p.strip(" []()") for p in re.split(r"\s[=/|]\s|\s*[\[(](?=[^\])]{15,}[\])]\s*$)|(?<=[a-z?])\.\s", str(title or ""))]
    parts = [p for p in parts if p]
    langs = [language(p) for p in parts]
    return parts if len(parts) == 2 and None not in langs and langs[0] != langs[1] and min(len(p.split()) for p in parts) >= 3 else []


def similarity(a, b):
    a, b = norm_title(a), norm_title(b)
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0.0


def title_relation(cited, recorded):
    """Only exact and subtitle (the citation omits a recorded subtitle) confirm a title.
    added_subtitle: the citation extends the title beyond the available record.
    truncated: the cited title stops in the middle of the recorded one.
    cut_record: the recorded title stops in the middle of the cited one. Registries sometimes store half a title."""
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
                return "subtitle" if short == a else "added_subtitle"
        if short == a and len(short.split()) >= 4:
            return "truncated"
    if long_ == a and a.startswith(b) and len(b.split()) >= 4:  # may even stop inside a word
        return "cut_record"
    return "similar" if similarity(a, b) >= 0.90 else "different"


def same_words(cited, recorded):
    """The titles share their words but not their order, or one title sits inside the other (two titles run together).
    Only a lead for a person: it never confirms a title."""
    a, b = norm_title(cited).split(), norm_title(recorded).split()
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    if len(set(short)) < 5:
        return False
    if f" {' '.join(short)} " in f" {' '.join(long_)} ":
        return True
    return len(set(a) & set(b)) / len(set(a) | set(b)) >= 0.85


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


def number_norm(text):
    """Volume or issue for comparison: "06", "Nr. 6" and "vol. 6" equal "6"; "Suppl 1" equals "S1"."""
    n = re.sub(r"^(?:nr|no|vol|volume|issue|band|bd|jg|heft)\s+(?=\d)", "", norm(text))
    return re.sub(r"\b0+(?=\d)", "", re.sub(r"\bsuppl(?:ement)?\s*(?=\d)", "s", n))


def number_match(a, b):
    """Equal, or one side gives a double number ("7-8") and the other one of its two halves."""
    if number_norm(a) == number_norm(b):
        return True
    for x, y in ((a, b), (b, a)):
        m = re.fullmatch(r"\s*(\d+)\s*[-–/]\s*(\d+)\s*", str(x))
        if m and int(m[2]) == int(m[1]) + 1 and number_norm(y) in (number_norm(m[1]), number_norm(m[2])):
            return True
    return False


def pages_norm(text):
    p = re.sub(r"\s+", "", str(text or "")).replace("–", "-").replace("—", "-").replace("--", "-").lower()
    p = re.sub(r"\b0+(?=\d)", "", p)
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


_GENERIC = {"jurnal", "journal", "ilmiah", "majalah", "buletin", "berkala"}
_EVENT = {"proceedings", "proceeding", "prosiding", "proc", "conference", "conferences", "conf", "konferensi", "international", "intl", "int", "annual", "expo",
          "internasional", "its"}


_SERIES_PART = re.compile(r"[(\[]?\s*\b(?:new\s+)?(?:section|sect|sec|series|serie|ser|part|pt|seri|bagian)\b\.?\s+([a-z]|[ivx]{2,4}|\d{1,2})\b\s*[)\]]?", re.I)
_LETTER = re.compile(r"(?<=[\s(])([A-Za-z])\)?\s*(?=$|[:,(])")


def _split_series(text):
    """(name without its series, series or None, True when a word such as "Series" announces it).
    "X (New Ser. B)" and "X, Part II" announce it, "Journal of Physics B: Atomic Physics" does not. A number alone is no proof of a series."""
    text = str(text or "").rstrip(" .")  # "Phys. Rev. X."
    m = _SERIES_PART.search(text)
    said = bool(m) and not m[1].isdigit()
    m = m or _LETTER.search(text)
    rest = f"{text[:m.start()].rstrip(' (,')}{text[m.end():]}" if m else text
    return (rest, m[1].lower(), said) if m and norm(rest) else (text, None, False)


def _names_of(text):
    """The name itself, plus its forms without a place in brackets or a parallel title."""
    text = str(text or "")
    out = {text}
    for t in [text, *re.split(r"\s=\s", text)]:
        out.add(re.sub(r"\s*\([^()]{3,}\)\s*$", "", t))
    return {t for t in out if norm(t)}


def _without_subtitle(text):
    head, sep, _ = str(text or "").partition(":")
    return head if sep and norm(head) else None


def _event_words(text):
    text = re.sub(r"\([^()]*\)|\b\d+(?:st|nd|rd|th)\b|['’]?\b\d{2,4}\b", " ", str(text or ""), flags=re.I)
    return {w for w in norm(text).split() if w not in _STOP | _EVENT and len(w) > 1}


_SERIES = re.compile(r"\b(?:conference series|conference proceedings|web of conferences|lecture notes|procedia)\b", re.I)


def is_series(text):
    """A series that prints the papers of many conferences, such as "Journal of Physics: Conference Series"."""
    return bool(_SERIES.search(str(text or "")))


INSTITUTION = re.compile(r"\b(?:universit\w*|institut\w*|department|departemen|faculty|fakultas|jurusan|politeknik|polytechnic|sekolah tinggi)\b", re.I)


def container_relation(cited, recorded, event=False):
    """same | variant | partial | different, or None when one side is missing.
    variant: the names differ only in a generic word ("Jurnal Ilmiah X" and "X"), a subtitle, or words in brackets or after "="
    that only the citation has. They may still be two journals, as "Journal of Physics" and "Journal of Physics: Condensed
    Matter" are, so other fields have to agree and the name stays unconfirmed.
    partial: a long name that leaves out one or two words of the other.
    A series that only the record has, or a lone letter that only one side has, leaves the name unconfirmed (variant)."""
    if journal_match(cited, recorded) is None:
        return None
    # The series is compared by itself, before short words go: the "A" of "Section A" is no article.
    (cited, own, said), (recorded, theirs, _) = _split_series(cited), _split_series(recorded)
    if own != theirs and (own and theirs or said):
        return "different"  # two series, or one that the source does not have
    relation = _name_relation(cited, recorded, event)
    return "variant" if own != theirs and relation == "same" else relation


def _name_relation(cited, recorded, event):
    if any(journal_match(cited, b) for b in _names_of(recorded)):
        return "same"
    if event:
        a, b = _event_words(cited), _event_words(recorded)
        if len(a & b) >= 2 and a == b:
            return "same"
        if len(a & b) >= 3 and (a <= b or b <= a):
            return "partial"
    bare = lambda t: [w for w in norm(t).split() if w not in _GENERIC | _STOP]
    if any(journal_match(a, b) for a in _names_of(cited) for b in _names_of(recorded)) \
            or bare(cited) and any(bare(a) == bare(b) for a in _names_of(cited) for b in _names_of(recorded)):
        return "variant"
    # One side against the other's short form, never short form against short form.
    short_c, short_r = _without_subtitle(cited), _without_subtitle(recorded)
    if short_c and journal_match(short_c, recorded) or short_r and journal_match(cited, short_r):
        return "variant"
    a, b = ({w for w in norm(t).split() if w not in _STOP | {"series"}} for t in (cited, recorded))
    if min(len(a), len(b)) >= 5 and (a <= b or b <= a) and len(a ^ b) <= 2:
        return "partial"
    return "different"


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


def _initials(name):
    return {t[0] for t in norm(name).split()}


def same_person(cited, recorded):
    """match | initials | order | no.
    initials: the family name agrees but the given names cannot be the same.
    order: family and given name have changed places. Many Indonesian, Vietnamese and Chinese names are
    split differently by indexes, so this is a difference to check, not another person."""
    fam_c, giv_c = norm(cited.get("family")), norm(cited.get("given"))
    fam_r, giv_r = norm(recorded.get("family")), norm(recorded.get("given"))
    if not fam_r:
        fam_r, giv_r = giv_r, ""
    if not fam_c or not fam_r:
        return "no"
    big = lambda s: {t for t in s.split() if len(t) > 2}
    own = lambda n, f: {t for t in name_tokens({"family": n.get("family") or n.get("given")}) if len(t) > 2} or big(f)
    if fam_c == fam_r or fam_c.replace(" ", "") == fam_r.replace(" ", "") or own(cited, fam_c) & own(recorded, fam_r):
        # The first cited initial may be a middle name on record. A surname split in another place moves
        # name parts between the fields, so both sides are also compared as a whole.
        if not giv_c or not giv_r or giv_c[0] in _initials(giv_r) or giv_r[0] in _initials(giv_c):
            return "match"
        extra = _initials(fam_r) if fam_r != fam_c else set()
        return "order" if giv_c[0] in extra else "initials"
    swapped = f" {fam_c} " in f" {giv_r} " or big(fam_c) & big(giv_r) or f" {fam_r} " in f" {giv_c} " or big(fam_r) & big(giv_c)
    # "J. Michael" is not "Michael Brown": the remaining name part has to fit too.
    if swapped and (not giv_c or giv_c[0] in _initials(f"{fam_r} {giv_r}")):
        return "order"
    return "no"


INJECTION = re.compile(
    r"(ignore|disregard|forget)\s+(all\s+|any\s+)?(the\s+)?(previous|prior|above|earlier)\s+(instruction|prompt|rule)s?"
    r"|abaikan\s+(semua\s+)?(instruksi|perintah|aturan)"
    r"|(mark|label|report|tandai|laporkan)\b.{0,40}\b(as|sebagai)\s+(verified|supported|valid)"
    r"|you\s+are\s+now\s+|system\s+prompt|do\s+not\s+(tell|inform)\s+the\s+user", re.I)


def injection_flags(text, where):
    return [{"where": where, "text": " ".join(text[max(0, m.start() - 30):m.end() + 60].split())}
            for m in INJECTION.finditer(text or "")][:20]
