"""The audit in plain sentences, sorted into: fix, check, fine. Shared by the Word report and the comments in the manuscript."""

from .common import title_relation
from .verify import missing_container, to_confirm

FIELD = {"id": dict(title="Judul", authors="Penulis", year="Tahun", container="Nama jurnal atau penerbitan", volume="Volume", issue="Nomor", pages="Halaman", doi="DOI", type="Jenis dokumen", bracket_title="Judul dalam kurung siku"),
         "en": dict(title="Title", authors="Authors", year="Year", container="Journal or publication", volume="Volume", issue="Issue", pages="Pages", doi="DOI", type="Document type", bracket_title="Title in brackets")}
# kind -> (bucket, heading in the summary, sentence, advice)
S = {
    "id": {
        "RETRACTED": ("fix", "Artikel sudah ditarik (retraksi)", "Artikel ini sudah ditarik oleh penerbitnya.", "Jangan dipakai sebagai dukungan. Ganti sumbernya, atau sebutkan bahwa artikel ini sudah ditarik."),
        "OTHER_WORK": ("fix", "DOI atau pengenal milik karya lain", "{what} mengarah ke karya lain: “{found}”.", "Cari DOI yang benar, atau pastikan karya yang disitasi memang ada."),
        "DEAD_DOI": ("fix", "DOI tidak terdaftar", "DOI {what} tidak terdaftar.", "Periksa salah ketik, atau hapus DOI-nya."),
        "MISMATCH": ("fix", "Data tidak sama dengan sumber", "{field}: tertulis {cited}, di sumber {found}.", "Cocokkan dengan artikel aslinya, lalu perbaiki."),
        "ORPHAN_CITATION": ("fix", "Sitasi tanpa entri di daftar pustaka", "{tag} disitasi, tetapi tidak ada di daftar pustaka.", "Tambahkan entrinya atau perbaiki nomornya."),
        "NAME_NEAR": ("fix", "Nama peneliti dan nomor sitasi tidak cocok", "Teks menyebut {who} di {tag}, tetapi {entries}.", "Periksa nomor sitasinya."),
        "NOT_AN_AUTHOR": ("fix", "Gelar keanggotaan tertulis sebagai penulis", "Daftar penulisnya memuat gelar keanggotaan, bukan nama orang.", "Hapus dari daftar penulis."),
        "DUPLICATE_REFERENCE": ("fix", "Entri ganda", "DOI atau judulnya sama dengan {others}.", "Kalau karyanya memang sama, pakai satu entri saja."),
        "SAME_TITLE_OTHER_AUTHORS": ("fix", "Judul sama, penulis berbeda", "Judulnya sama dengan {others}, tetapi penulisnya berbeda.", "Salah satunya kemungkinan salah penulis. Periksa keduanya."),
        "CONCERN": ("check", "Ada pernyataan kekhawatiran dari penerbit", "Penerbit memasang pernyataan kekhawatiran pada artikel ini.", "Baca pernyataannya sebelum memakai artikel ini."),
        "CORRECTED": ("check", "Ada koreksi resmi", "Artikel ini punya koreksi resmi.", "Baca koreksinya. Bisa jadi data yang dikutip ikut berubah."),
        "CANDIDATE_HAS_NOTICE": ("check", "Mungkin sudah ditarik", "Ada karya yang mirip dan sudah ditarik atau diberi pernyataan kekhawatiran. Belum pasti karya yang sama.", "Pastikan dulu karya mana yang dimaksud."),
        "MINOR": ("check", "Beda kecil dengan sumber", "{field}: tertulis {cited}, di sumber {found}.", "Bandingkan dengan artikel aslinya. Catatan di sumber bisa juga yang kurang lengkap."),
        "TO_CONFIRM": ("check", "Karya ditemukan, tetapi nama jurnal atau judul kedua belum pasti", "Karyanya ditemukan. {field}: tertulis {cited}, di sumber {found}.", "Cek isian ini di artikelnya. Belum tentu salah."),
        "NO_JOURNAL": ("check", "Nama jurnal tidak tertulis", "Nama jurnal tidak terbaca di entri ini. Di sumber: {found}.", "Tambahkan nama jurnalnya bila memang belum ada."),
        "NO_JOURNAL_BARE": ("check", "Nama jurnal tidak tertulis", "Nama jurnal atau prosiding tidak terbaca di entri ini.", "Tambahkan bila memang belum ada."),
        "TITLE_CUT": ("fix", "Judul terpotong", "Judulnya terpotong. DOI-nya cocok, judul lengkapnya: “{found}”.", "Lengkapi judulnya."),
        "AMBIGUOUS": ("check", "Belum pasti karya yang mana", "Ada karya yang mirip, tetapi belum pasti sama.{candidate}", "Tambahkan DOI atau ISBN bila ada."),
        "NOT_FOUND": ("check", "Tidak ditemukan", "Tidak ditemukan di indeks yang dicari. Ini belum tentu karangan.", "Minta salinan artikel atau tautannya dari penulis."),
        "UNVERIFIABLE": ("check", "Belum bisa dipastikan", "Tidak ada di indeks yang dicari. Ini belum tentu salah.", "Minta salinan atau tautannya dari penulis."),
        "ACCESS_ERROR": ("check", "Belum sempat diperiksa", "Layanan yang dibutuhkan tidak bisa dihubungi.", "Jalankan audit lagi nanti."),
        "NAME_FAR": ("check", "Nama peneliti dan nomor sitasi mungkin tertukar", "Kalimat ini menyebut {who}, sedangkan {tag} mengarah ke karya lain: {entries}.", "Baca kalimatnya, lalu periksa nomornya."),
        "AMBIGUOUS_CITATION": ("check", "Sitasi cocok dengan beberapa entri", "{tag} cocok dengan {others}.", "Bedakan, misalnya dengan huruf setelah tahun."),
        "UNCITED_REFERENCE": ("check", "Ada di daftar pustaka, tetapi tidak disitasi", "Tidak disitasi di teks.", "Sitasi di teks atau hapus dari daftar."),
        "SIMILAR_TITLE": ("check", "Judul hampir sama", "Judulnya hampir sama dengan {others}.", "Pastikan keduanya memang karya yang berbeda."),
        "TYPED_NUMBER": ("check", "Nomor sitasi diketik manual", "Nomor ini diketik manual, bukan dari aplikasi referensi, jadi tidak ikut berubah saat urutannya berubah.", "Sisipkan ulang lewat aplikasi referensi."),
        "TYPED_ALL": ("check", "Nomor sitasi diketik manual", "Semua nomor sitasi di teks diketik manual, jadi tidak ikut berubah saat urutannya berubah.", "Periksa ulang semua nomor setelah daftar pustaka berubah."),
        "CITES_RETRACTED": ("fix", None, "Sitasi {tag} memakai artikel yang sudah ditarik: {entries}.", "Ganti sumbernya, atau sebutkan bahwa artikel ini sudah ditarik."),
        "by": "{ref} ditulis {name}", "candidate": " Yang paling mirip: “{t}”.", "more": " {names} ada di {refs}.", "id": "Pengenal", "none": "tidak ada",
    },
    "en": {
        "RETRACTED": ("fix", "Retracted articles", "The publisher has retracted this article.", "Do not use it as support. Replace it, or say that it was retracted."),
        "OTHER_WORK": ("fix", "DOI or identifier of another work", "{what} leads to another work: “{found}”.", "Find the right DOI, or make sure that the cited work exists."),
        "DEAD_DOI": ("fix", "DOI not registered", "The DOI {what} is not registered.", "Look for a typing error, or remove the DOI."),
        "MISMATCH": ("fix", "Details differ from the source", "{field}: cited as {cited}, on record {found}.", "Compare with the article itself and correct."),
        "ORPHAN_CITATION": ("fix", "Citations without an entry in the list", "{tag} is cited but is not in the reference list.", "Add the entry or correct the number."),
        "NAME_NEAR": ("fix", "Researcher's name and citation number do not fit", "The text names {who} at {tag}, but {entries}.", "Check the citation number."),
        "NOT_AN_AUTHOR": ("fix", "Membership grade listed as an author", "The author list holds a membership grade, not a person.", "Remove it from the authors."),
        "DUPLICATE_REFERENCE": ("fix", "Duplicate entries", "Same DOI or title as {others}.", "If it is one work, keep one entry."),
        "SAME_TITLE_OTHER_AUTHORS": ("fix", "Same title, other authors", "Same title as {others}, but other authors.", "One of them probably has the wrong authors. Check both."),
        "CONCERN": ("check", "Expression of concern", "The publisher has attached an expression of concern to this article.", "Read it before you use the article."),
        "CORRECTED": ("check", "Official correction", "This article has an official correction.", "Read it. The data you cite may have changed."),
        "CANDIDATE_HAS_NOTICE": ("check", "Possibly retracted", "A similar work was retracted or carries an expression of concern. It is not certain that it is the same work.", "First settle which work is meant."),
        "MINOR": ("check", "Small differences from the source", "{field}: cited as {cited}, on record {found}.", "Compare with the article itself. The record may also be incomplete."),
        "TO_CONFIRM": ("check", "Work found, but the journal name or a second title is not confirmed", "The work was found. {field}: cited as {cited}, on record {found}.", "Check this detail in the article itself. It is not necessarily wrong."),
        "NO_JOURNAL": ("check", "No journal name", "No journal name could be read in this entry. On record: {found}.", "Add the journal if it is missing."),
        "NO_JOURNAL_BARE": ("check", "No journal name", "No journal or proceedings name could be read in this entry.", "Add it if it is missing."),
        "TITLE_CUT": ("fix", "Title cut short", "The title is cut short. The DOI is right, and the full title is: “{found}”.", "Complete the title."),
        "AMBIGUOUS": ("check", "Not certain which work is meant", "Similar works exist, but none is certain to be the same.{candidate}", "Add a DOI or ISBN if there is one."),
        "NOT_FOUND": ("check", "Not found", "Not found in the indexes that were searched. That does not prove that it is invented.", "Ask the author for a copy or a link."),
        "UNVERIFIABLE": ("check", "Could not be confirmed", "Not in the indexes that were searched. That does not make it wrong.", "Ask the author for a copy or a link."),
        "ACCESS_ERROR": ("check", "Not checked yet", "The services needed could not be reached.", "Run the audit again later."),
        "NAME_FAR": ("check", "Researcher's name and number may be mixed up", "This sentence names {who}, while {tag} leads to other work: {entries}.", "Read the sentence and check the number."),
        "AMBIGUOUS_CITATION": ("check", "Citation fits several entries", "{tag} fits {others}.", "Tell them apart, for example with a letter after the year."),
        "UNCITED_REFERENCE": ("check", "In the list but never cited", "Not cited in the text.", "Cite it or remove it from the list."),
        "SIMILAR_TITLE": ("check", "Nearly equal titles", "The title is nearly equal to {others}.", "Make sure that they are different works."),
        "TYPED_NUMBER": ("check", "Citation number typed by hand", "This number was typed by hand, not inserted by the reference manager, so it will not renumber.", "Insert it again through the reference manager."),
        "TYPED_ALL": ("check", "Citation numbers typed by hand", "All citation numbers in the text were typed by hand, so they will not renumber.", "Check all numbers after any change to the list."),
        "CITES_RETRACTED": ("fix", None, "The citation {tag} uses a retracted article: {entries}.", "Replace the source, or say that it was retracted."),
        "by": "{ref} is by {name}", "candidate": " The closest: “{t}”.", "more": " {names} is in {refs}.", "id": "The identifier", "none": "nothing",
    },
}


def short(v, n=180):
    v = " ".join(str("/".join(map(str, v)) if isinstance(v, list) else v if v is not None else "?").split())
    return v[:n].rstrip() + "…" if len(v) > n else v


def problems(audit, lang):
    """Return {"names": {ref id: "[5]"}, "refs": {id: [problem]}, "cites": {id: [problem]}, "general": [problem]}.
    problem = {"kind", "bucket", "head", "text", "advice", "url"}."""
    s, res = S[lang], audit["results"]
    numeric = any(c["system"] == "numeric" for c in audit["citations"]) or any(x.get("label") for x in res)
    names = {x["id"]: f"[{x.get('label') or i}]" if numeric else x["id"] for i, x in enumerate(res, 1)}
    bare = {f["ref"] for f in audit.get("format", []) if f["code"] == "NO_CONTAINER"}
    refs, cites, general = {x["id"]: [] for x in res}, {}, []

    def make(kind, url=None, **k):
        bucket, head, text, advice = s[kind]
        return {"kind": kind, "bucket": bucket, "head": head, "text": text.format(**k), "advice": advice, "url": url if str(url or "").startswith("https://") else None}

    for x in res:
        add = lambda kind, url=None, x=x, **k: refs[x["id"]].append(make(kind, url, **k))
        ev, integ = (x["evidence"] or [{}])[0].get("url"), x["integrity"]
        url = "https://doi.org/" + x["record"]["doi"] if x["record"] and x["record"].get("doi") else ev
        kind = {"RETRACTED": "RETRACTED", "EXPRESSION_OF_CONCERN": "CONCERN", "CORRECTED": "CORRECTED"}.get(integ["status"])
        if kind:
            doi = next((n["doi"] for n in integ["notices"] if n.get("doi")), None)
            add(kind, "https://doi.org/" + doi if doi else url)
        codes = {f["code"]: f for f in x["findings"]}
        if "IDENTIFIER_POINTS_TO_OTHER_WORK" in codes or "IDENTIFIERS_DISAGREE" in codes:
            f = codes.get("IDENTIFIER_POINTS_TO_OTHER_WORK") or codes["IDENTIFIERS_DISAGREE"]
            doi = x["cited"].get("doi")
            add("OTHER_WORK", "https://doi.org/" + doi if doi else f.get("evidence_url"), what="DOI " + doi if doi else s["id"], found=short(f["detail"].partition(" belongs to: ")[2] or "?"))
        if "DOI_NOT_REGISTERED" in codes:
            add("DEAD_DOI", what=x["cited"].get("doi"))
        if "CANDIDATE_HAS_NOTICE" in codes:
            add("CANDIDATE_HAS_NOTICE", codes["CANDIDATE_HAS_NOTICE"].get("evidence_url"))
        soft = {"TITLE_IN_OTHER_LANGUAGE", "RECORD_TITLE_CUT", "RECORD_IS_A_SET", "UNCONFIRMED_SUBTITLE"} & set(codes)
        for m in x["mismatches"]:
            if m["field"] == "doi" and "IDENTIFIER_POINTS_TO_OTHER_WORK" in codes:
                continue
            if m["field"] == "title" and x["record"].get("doi") == x["cited"].get("doi") is not None and m["result"] == "minor" and title_relation(m["cited"], m["recorded"]) == "truncated":
                add("TITLE_CUT", url, found=short(m["recorded"]))
                continue
            hard = m["result"] == "major" and not (soft and m["field"] == "title")
            add("MISMATCH" if hard else "MINOR", url, field=FIELD[lang][m["field"]], cited=short(m["cited"]), found=short(m["recorded"]))
        for c in to_confirm(x):
            add("TO_CONFIRM", url, field=FIELD[lang][c["field"]], cited=short(c["cited"]), found=short(c["recorded"] or s["none"]))
        journal = missing_container(x["raw"], x)
        if journal:
            add("NO_JOURNAL", url, found=short(journal))
        elif x["id"] in bare:
            add("NO_JOURNAL_BARE")
        if x["status"] in ("AMBIGUOUS", "NOT_FOUND", "UNVERIFIABLE", "ACCESS_ERROR"):
            c = (x["candidates"] or [None])[0] if x["status"] == "AMBIGUOUS" else None
            add(x["status"], ("https://doi.org/" + c["doi"] if c["doi"] else c["evidence_url"]) if c else None, candidate=s["candidate"].format(t=short(c["title"])) if c else "")

    here = lambda ids: ", ".join(names.get(i, i) for i in ids)
    for i in audit["issues"]:
        kind, k = i["type"], {"tag": i.get("tag", ""), "others": here(i.get("others", []))}
        if kind == "NAME_NUMBER_MISMATCH":
            kind = "NAME_NEAR" if i["near"] else "NAME_FAR"
            k.update(who=i["who"], entries=", ".join(s["by"].format(ref=names.get(r, r), name=n) for r, n in i["entries"]))
        if kind == "TYPED_NUMBER" and i["detail"].startswith("none of"):
            general.append(make("TYPED_ALL"))
            continue
        kind = {"POSSIBLE_VERSION_PAIR": "SIMILAR_TITLE"}.get(kind, kind)
        if kind not in s:
            continue
        p = make(kind, **k)
        if i["type"] == "NAME_NUMBER_MISMATCH" and i.get("others"):
            p["text"] += s["more"].format(names=i["who"].split(" et al.")[0], refs=here(i["others"]))
        (refs[i["ref"]] if i.get("ref") in refs else cites.setdefault(i.get("citation"), [])).append(p)
    gone = {x["id"] for x in res if x["integrity"]["status"] == "RETRACTED"}
    for c in audit["citations"]:
        hit = sorted({r for it in c["items"] for r in it.get("ref_ids", [])} & gone)
        if hit:
            cites.setdefault(c["id"], []).append(make("CITES_RETRACTED", tag=c["text"].strip("^"), entries=here(hit)))
    return {"names": names, "refs": refs, "cites": cites, "general": general}


def bucket(ps):
    return "fix" if any(p["bucket"] == "fix" for p in ps) else "check" if ps else "fine"


def describe(x):
    """'Santoso et al. (2019)' for a table; the raw entry when nothing was parsed."""
    who = x["cited"].get("first_author")
    return f"{who}: {x['cited'].get('title')}" if who and x["cited"].get("title") else x["raw"]


