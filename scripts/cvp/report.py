"""Markdown, CSV and JSON output in Indonesian or English."""
import csv
import html
import json
import re

from .common import BIB_STATUS, INTEGRITY_STATUS
from .plain import FIELD
from .verify import missing_container, open_fields, web_only

T = {
    "id": dict(title="Laporan audit referensi", source="Sumber", made="Dibuat", summary="Ringkasan", total="Jumlah referensi", bib="Status bibliografi",
               integ="Status integritas", crit="Temuan kritis", none="Tidak ada.", links="Konsistensi sitasi", fmt="Pemeriksaan format",
               per="Tabel referensi", claims="Audit klaim", limits="Batas cakupan", prop="Usulan perbaikan (belum diterapkan)", cand="Kandidat untuk diperiksa",
               h=["ID", "Referensi asli", "Status", "Keyakinan", "Metadata pada sumber", "Perbedaan", "Bukti", "Diakses", "Integritas", "Rekomendasi"],
               ch=["Lokasi", "Klaim", "Sitasi", "Bukti yang dibaca", "Status", "Keyakinan", "Alasan", "Sumber"], cited="tertulis", rec="tercatat",
               style="Gaya terdeteksi", conf="keyakinan", inj="Teks mirip instruksi di dalam dokumen (diabaikan, diperlakukan sebagai data)",
               act={"VERIFIED": "Tidak perlu perubahan.", "METADATA_MISMATCH": "Cocokkan dengan sumber, lalu perbaiki.", "AMBIGUOUS": "Pilih secara manual; tambahkan DOI/ISBN.",
                    "NOT_FOUND": "Cari dokumen aslinya. Belum tentu palsu.", "UNVERIFIABLE": "Periksa di repositori, GARUDA, atau lembaga penerbit.", "ACCESS_ERROR": "Ulangi saat jaringan tersedia."},
               ret="Jangan dipakai sebagai dukungan; baca pemberitahuan retraksi.", eoc="Baca pernyataan kekhawatiran sebelum memakai.", cor="Baca koreksinya.",
               lim=["VERIFIED berarti karya itu ada dan metadata yang dibandingkan cocok. Kolom perbedaan menyebut bagian yang tidak bisa diperiksa. Status ini tidak menilai mutu atau isi karya.",
                    "NOT_FOUND tidak sama dengan palsu, dan ACCESS_ERROR bukan hasil negatif.",
                    "NO_NOTICE_FOUND tidak menjamin karya bebas dari retraksi.",
                    "OpenAlex dan Semantic Scholar memakai data Crossref, jadi kecocokan di antaranya bukan konfirmasi independen."],
               found="Karya ditemukan.", web="Buktinya hanya satu halaman web. Buka tautannya dan pastikan itu halaman karya ini.", look="Cek sendiri: ", fields={k: v if k == "doi" else v.lower() for k, v in FIELD["id"].items()},
               unchecked="tidak bisa dipastikan dari catatan sumber", unread="tidak diperiksa (tidak terbaca di entri)", noclaims="Dukungan klaim belum dinilai.", srcfail="Sumber yang gagal diakses"),
    "en": dict(title="Reference audit report", source="Source", made="Created", summary="Summary", total="References", bib="Bibliographic status",
               integ="Integrity status", crit="Critical findings", none="None.", links="Citation consistency", fmt="Format check", per="Reference table",
               claims="Claim audit", limits="Limits of this audit", prop="Proposed corrections (not applied)", cand="Candidates to check",
               h=["ID", "Original reference", "Status", "Confidence", "Metadata on record", "Differences", "Evidence", "Accessed", "Integrity", "Recommendation"],
               ch=["Location", "Claim", "Citation", "Evidence read", "Status", "Confidence", "Reason", "Source"], cited="cited", rec="on record",
               style="Detected style", conf="confidence", inj="Instruction-like text inside the document (ignored, treated as data)",
               act={"VERIFIED": "No change needed.", "METADATA_MISMATCH": "Compare with the source and correct.", "AMBIGUOUS": "Choose by hand; add a DOI or ISBN.",
                    "NOT_FOUND": "Look for the original document. Not proof of fabrication.", "UNVERIFIABLE": "Check the repository, GARUDA or the issuing body.", "ACCESS_ERROR": "Run again when the network is available."},
               ret="Do not use as support; read the retraction notice.", eoc="Read the expression of concern before use.", cor="Read the correction.",
               lim=["VERIFIED means that the work exists and the compared metadata agree. The differences column names what could not be checked. It does not rate the work's quality or content.",
                    "NOT_FOUND is not the same as fabricated, and ACCESS_ERROR is not a negative result.",
                    "NO_NOTICE_FOUND does not guarantee that a work has never been retracted.",
                    "OpenAlex and Semantic Scholar re-use Crossref data, so agreement between them is not independent confirmation."],
               found="Work found.", web="The only evidence is a web page. Open the link and make sure that it is the page of this work.", look="Check by hand: ", fields={k: v if k == "doi" else v.lower() for k, v in FIELD["en"].items()},
               unchecked="not confirmed by the record", unread="not checked (no value read in the entry)", noclaims="Claim support was not assessed.", srcfail="Sources that could not be reached"),
}


def esc(s, n=400):
    """Text from documents and the web is data: neutralise Markdown, HTML and table breaks."""
    s = " ".join(str(s if s is not None else "").split())
    s = s[:n] + ("…" if len(s) > n else "")
    s = html.escape(s, quote=False)
    return re.sub(r"([\\`*_|\[\]!~])", r"\\\1", s)


def _link(u):
    u = str(u or "")
    return "<" + u.replace("<", "%3C").replace(">", "%3E").replace("|", "%7C").replace(" ", "%20") + ">" if u.startswith("https://") else esc(u)


def _meta(r):
    if not r:
        return ""
    au = [a["family"] or a["given"] for a in r["authors"]]
    who = ", ".join(au[:3]) + (" et al." if len(au) > 3 else "")
    bits = [who.rstrip("."), f"({r['years'][0]})" if r["years"] else "", r["title"] or "", (r["container"] or [""])[0],
            (r["volume"] or "") + (f"({r['issue']})" if r["issue"] else ""), r["pages"] or "", f"doi:{r['doi']}" if r["doi"] else ""]
    return ". ".join(str(b) for b in bits if b)


def _advice(x, t):
    k = x["integrity"]["status"]
    look = open_fields(x)
    act = " ".join(filter(None, [t["found"] if (look or web_only(x)) and x["status"] == "VERIFIED" else t["act"][x["status"]], t["web"] if web_only(x) else "", look and t["look"] + ", ".join(t["fields"][f] for f in look) + "."]))
    return " ".join(filter(None, [{"RETRACTED": t["ret"], "EXPRESSION_OF_CONCERN": t["eoc"], "CORRECTED": t["cor"]}.get(k), None if x["status"] == "VERIFIED" and k in ("RETRACTED", "EXPRESSION_OF_CONCERN", "CORRECTED") and not look else act]))


def _diff(x, t):
    on_record = {c["field"]: f" ({c['cited']} → {c['recorded']})" for c in x["comparison"] if c["field"] in x.get("unchecked", ()) and c["recorded"]}
    gaps = [f"{t[k]}: {', '.join(f + on_record.get(f, '') for f in x[k])}" for k in ("unchecked", "unread") if x.get(k)]
    return "; ".join([f"{m['field']}: {m['cited']} → {'/'.join(map(str, m['recorded'])) if isinstance(m['recorded'], list) else m['recorded']}"
                     + (f" ({m['note']})" if m["note"] else "") for m in x["mismatches"]] + gaps)


def markdown(a, lang="id", bibliography=None):
    t, o = T[lang], []
    res = a["results"]
    o += [f"# {t['title']}", "", f"- {t['source']}: {esc(a['source'])}", f"- {t['made']}: {a['created']}", ""]
    o += [f"## {t['summary']}", "", f"{t['total']}: {len(res)}", ""]
    for name, keys, get in ((t["bib"], BIB_STATUS, lambda x: x["status"]), (t["integ"], INTEGRITY_STATUS, lambda x: x["integrity"]["status"])):
        o += [f"| {name} | n |", "|---|---|"] + [f"| {k} | {sum(get(x) == k for x in res)} |" for k in keys if any(get(x) == k for x in res)] + [""]
    st = a.get("style")
    if st and (st["style"] or st["in_text_system"]):
        o += [f"{t['style']}: {st['style'] or '?'} ({t['conf']}: {st['confidence']}). {esc(st['reason'])}", ""]
    o += [f"## {t['crit']}", ""]
    crit = []
    for x in res:
        crit += [f"- **{x['id']}** {f['code']}: {esc(f['detail'])} {_link(f.get('evidence_url')) if f.get('evidence_url') else ''}".rstrip()
                 for f in x["findings"] if f["severity"] == "critical"]
        if x["integrity"]["status"] in ("RETRACTED", "EXPRESSION_OF_CONCERN"):
            n = [n for n in x["integrity"]["notices"] if n.get("doi")]
            crit.append(f"- **{x['id']}** {x['integrity']['status']}: " + ("; ".join(sorted({f"{esc(k['type'])} {_link('https://doi.org/' + k['doi'])} ({k.get('date') or '?'})" for k in n}))
                                                                          or _link(x["integrity"]["notices"][0]["evidence_url"])))
        if x["status"] == "NOT_FOUND":
            crit.append(f"- **{x['id']}** NOT_FOUND: {esc(x['reason'])}")
    o += (crit or [t["none"]]) + [""]
    if a.get("warnings"):
        o += [f"## {t['inj']}", ""] + [f"- {esc(w['where'])}: “{esc(w['text'], 160)}”" for w in a["warnings"]] + [""]
    o += [f"## {t['links']}", ""] + ([f"- {i['type']} ({i.get('citation') or i.get('ref')}): {esc(i['detail'])}" for i in a["issues"]] or [t["none"]]) + [""]
    o += [f"## {t['fmt']}", ""] + ([f"- {i['code']}: {esc(i['detail'])}" for i in a["format"]] or [t["none"]]) + [""]
    o += [f"## {t['per']}", "", "| " + " | ".join(t["h"]) + " |", "|" + "---|" * len(t["h"])]
    for x in res:
        ev = "<br>".join(_link(e["url"]) for e in x["evidence"][:3])
        o.append("| " + " | ".join([x["id"] + (f" [{x['label']}]" if x.get("label") else ""), esc(x["raw"], 500), x["status"], x["confidence"], esc(_meta(x["record"])),
                                    esc(_diff(x, t)), ev, x["evidence"][0]["accessed"][:10] if x["evidence"] else "", x["integrity"]["status"],
                                    esc(_advice(x, t))]) + " |")
    o.append("")
    c = [x for x in res if x["candidates"] and x["status"] != "VERIFIED"]
    if c:
        o += [f"## {t['cand']}", ""]
        for x in c:
            o.append(f"- **{x['id']}** ({esc(x['reason'])})")
            o += [f"  - {esc(k['title'])} ({(k['years'] or ['?'])[0]}), {_link('https://doi.org/' + k['doi'] if k['doi'] else k['evidence_url'])}" for k in x["candidates"]]
        o.append("")
    p = proposals(res)
    if p:
        o += [f"## {t['prop']}", ""] + [f"- **{q['id']}** {q['field']}: {esc(q['original'])} → {esc(q['proposed'])} ({_link(q['evidence_url'])})" for q in p] + [""]
    if bibliography:
        o += [f"### {esc(bibliography['title'])}", ""] + [f"- {esc(s, 900)}" for _, s in bibliography["entries"]] + [""]
    o += [f"## {t['claims']}", ""]
    if a.get("claims"):
        o += ["| " + " | ".join(t["ch"]) + " |", "|" + "---|" * len(t["ch"])]
        for k in a["claims"]:
            e = k.get("evidence") or {}
            why = "; ".join(filter(None, [k.get("reason"), *k["gate_notes"], f"direct quote: {k['direct_quote_check']}" if k["direct_quote_check"] else ""]))
            q = f"{e.get('access', 'none')}" + (f": “{e['quote']}”" if e.get("quote") else "") + (f" ({e['page']})" if e.get("page") else "")
            o.append("| " + " | ".join([esc(k.get("location")), esc(k["claim"]), esc(k.get("ref_id")), esc(q), k["status"], k["confidence"], esc(why),
                                        _link(e.get("url")) + " " + esc((e.get("accessed") or "")[:10])]) + " |")
    else:
        o.append(t["noclaims"])
    fails = sorted({f"{s['source']}: {s.get('detail', '')}" for x in res for s in x["search_log"] if s["outcome"] == "access error"})
    o += ["", f"## {t['limits']}", ""] + [f"- {x}" for x in t["lim"]] + [f"- {esc(n)}" for n in a["notes"]]
    if fails:
        o += [f"- {t['srcfail']}: " + "; ".join(esc(f, 160) for f in fails[:12])]
    return "\n".join(o) + "\n"


def proposals(results):
    """Field corrections taken from the matched record, each with its evidence. Nothing is applied."""
    out = []
    for x in results:
        if not x["record"] or x["status"] not in ("METADATA_MISMATCH", "VERIFIED"):
            continue
        # A record whose own title conflicts is another work, never a source of corrections.
        if any(c["field"] == "title" and c["result"] == "major" for c in x["comparison"]):
            continue
        # Registry titles can be incomplete. Do not propose deleting an unconfirmed subtitle.
        unconfirmed = any(f["code"] in ("UNCONFIRMED_SUBTITLE", "RECORD_TITLE_CUT") for f in x["findings"])
        journal = missing_container(x["raw"], x)
        if journal:
            out.append({"id": x["id"], "field": "container", "original": None, "proposed": journal, "evidence_url": x["record"]["evidence_url"]})
        for m in x["mismatches"]:
            if m["field"] == "title" and unconfirmed:
                continue
            if m["field"] != "type":
                v = m["recorded"]
                out.append({"id": x["id"], "field": m["field"], "original": m["cited"], "proposed": v[0] if isinstance(v, list) else v,
                            "evidence_url": x["record"]["evidence_url"]})
        for f in x["findings"]:
            if f["code"] == "DOI_AVAILABLE" or f["code"] == "DOI_NOT_REGISTERED" and x["record"].get("doi") and not any(m["field"] == "doi" for m in x["mismatches"]):
                out.append({"id": x["id"], "field": "doi", "original": None, "proposed": x["record"]["doi"], "evidence_url": x["record"]["evidence_url"]})
    return out


def _cell(v):
    """Stop spreadsheet formulas that arrive inside a reference."""
    s = " ".join(str(v if v is not None else "").split())
    return "'" + s if s[:1] in "=+-@" else s


def write_csv(path, a):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["id", "label", "original", "status", "confidence", "reason", "record", "differences", "evidence_urls", "accessed", "integrity",
                    "notice_dois", "findings", "recommendation"])
        for x in a["results"]:
            w.writerow([_cell(v) for v in (x["id"], x["label"], x["raw"], x["status"], x["confidence"], x["reason"], _meta(x["record"]), _diff(x, T["en"]),
                        " ".join(e["url"] for e in x["evidence"]), x["evidence"][0]["accessed"] if x["evidence"] else "", x["integrity"]["status"],
                        " ".join(sorted({n["doi"] for n in x["integrity"]["notices"] if n.get("doi")})),
                        "; ".join(f["code"] + ": " + f["detail"] for f in x["findings"]), _advice(x, T["en"]))])


def write_json(path, a):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(a, f, ensure_ascii=False, indent=1)
