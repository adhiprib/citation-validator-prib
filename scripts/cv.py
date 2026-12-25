#!/usr/bin/env python3
"""citation-validator-prib command line. Run `python cv.py -h`."""
import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from cvp import __version__, claims, report, sources, styles, verify, web, worddoc  # noqa: E402
from cvp.citations import find_citations, link, name_mismatches, typed_numbers  # noqa: E402
from cvp.common import injection_flags  # noqa: E402
from cvp.extract import extract  # noqa: E402
from cvp.net import Client, now  # noqa: E402


def load(a):
    doc = extract(a.input, getattr(a, "list", False))
    if getattr(a, "refs", None):  # fields reviewed by hand; raw text still comes from the document
        fixed = {r["id"]: r for r in json.loads(pathlib.Path(a.refs).read_text(encoding="utf-8"))["refs"]}
        for r in doc["refs"]:
            r.update({k: v for k, v in fixed.get(r["id"], {}).items() if k not in ("id", "raw", "label")})
    cites = find_citations(doc["body"], len(doc["refs"]), any(r.get("label") for r in doc["refs"]))
    issues = link(cites, doc["refs"])
    return doc, cites, name_mismatches(doc["body"], cites, doc["refs"]) + issues + typed_numbers(cites, doc.get("fields"))


def dump(obj, path=None):
    s = json.dumps(obj, ensure_ascii=False, indent=1)
    if path:
        pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(path).write_text(s, encoding="utf-8")
    else:
        print(s)


def protect_inputs(a):
    """Stop before anything is written when an output file is one of the input files."""
    if not a.out:
        return
    out = pathlib.Path(a.out)
    if a.cmd == "audit":
        targets = [out / n for n in ("audit.json", "audit.csv", "report.md", "report.docx", "web_search.json", "pending_urls.json", commented_copy(a).name)]
    else:
        targets = [out, pathlib.Path(f"{out}.mapping.json")]
    given = [a.input] + [getattr(a, k, None) for k in ("refs", "manual", "scispace", "web", "claims", "responses")]
    for src in map(pathlib.Path, filter(None, given)):
        for t in targets:
            if t.resolve() == src.resolve() or t.exists() and src.exists() and t.samefile(src):  # samefile: links, and names that differ in case only
                sys.exit(f"choose another output {'folder' if a.cmd == 'audit' else 'file'}: {src} would be overwritten")


def commented_copy(a):
    return pathlib.Path(a.out) / f"{pathlib.Path(a.input).stem}-{'komentar' if a.lang == 'id' else 'comments'}.docx"


def cmd_extract(a):
    doc, cites, issues = load(a)
    dump({"source": doc["source"], "notes": doc["notes"], "warnings": doc["warnings"], "refs": doc["refs"], "citations": cites, "issues": issues,
          "style": styles.detect(cites, doc["refs"])}, a.out)


def cmd_audit(a):
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cl = Client(a.cache or out / "cache", offline=a.offline, timeout=a.timeout)
    if a.responses:
        print(f"imported {cl.import_bundle(a.responses)} recorded responses")
    doc, cites, issues = load(a)
    manual = {}
    if a.manual:
        for m in json.loads(pathlib.Path(a.manual).read_text(encoding="utf-8")):
            if not (str(m.get("evidence_url", "")).startswith("https://") and m.get("accessed") and m.get("title")):
                sys.exit("each manual record needs ref_id, title, evidence_url (https) and accessed")
            manual.setdefault(m["ref_id"], []).append({k: v for k, v in m.items() if k != "ref_id"})
    leads = {}
    if a.scispace:
        for m in json.loads(pathlib.Path(a.scispace).read_text(encoding="utf-8")):
            p = m.get("paper") or {}
            if not (m.get("ref_id") and m.get("accessed") and p.get("title") and str(p.get("url", "")).startswith("https://scispace.com/")):
                sys.exit("each SciSpace item needs ref_id, accessed and paper (the unchanged reply of the connector's fetch tool)")
            leads.setdefault(m["ref_id"], []).append(sources.scispace_record(m))
    web_notes, web_warnings = {}, []
    if a.web:
        for m in json.loads(pathlib.Path(a.web).read_text(encoding="utf-8")):
            if not (m.get("ref_id") and m.get("accessed")):
                sys.exit("each web item needs ref_id and accessed")
            note = web_notes.setdefault(m["ref_id"], {"outcome": "no result"})
            if m.get("result") == "none":
                continue
            try:
                r, why = web.web_record(m)
            except ValueError as e:
                sys.exit(f"{m['ref_id']}: {e}")
            web_warnings += injection_flags(m["page_text"], m["evidence_url"])
            if r:
                leads.setdefault(m["ref_id"], []).append(r)
                note["outcome"] = "found"
            if why:
                note["detail"] = "; ".join(filter(None, [note.get("detail"), f"{m['evidence_url']}: {'; '.join(why)}"]))
    use = tuple(a.sources.split(",")) if a.sources else verify.DEFAULT_SOURCES
    check = lambda r: verify.verify(r, cl, use, manual.get(r["id"], ()), leads.get(r["id"], ()), web_notes.get(r["id"]))
    results = [check(r) for r in doc["refs"]]
    if not a.offline and cl.answered:  # what was answered is cached or kept, so only the gaps are asked again
        cl.recheck()
        results = [check(r) if x["status"] == "ACCESS_ERROR" else x for r, x in zip(doc["refs"], results)]
    issues = [i for i in issues if not (i["type"] == "NAME_NUMBER_MISMATCH" and verify.names_fit_records(i, results))]
    st = styles.detect(cites, doc["refs"])
    au = {"tool": f"citation-validator-prib {__version__}", "source": doc["source"], "created": now(), "results": results, "issues": issues,
          "citations": cites, "style": st, "format": styles.validate(doc, cites, a.style or (st["style"] if st["confidence"] != "low" else None)),
          "warnings": doc["warnings"] + web_warnings, "notes": doc["notes"], "claims": []}
    held = {x["id"] for x in results if verify.holds_container(x)}
    au["format"] = [f for f in au["format"] if not (f["code"] == "NO_CONTAINER" and f["ref"] in held)]
    if a.claims:
        p = pathlib.Path(a.claims)
        au["claims"] = [claims.gate(c, results, p.parent) for c in json.loads(p.read_text(encoding="utf-8"))]
    report.write_json(out / "audit.json", au)
    report.write_csv(out / "audit.csv", au)
    (out / "report.md").write_text(report.markdown(au, a.lang), encoding="utf-8")
    files = worddoc.write_report(out / "report.docx", au, a.lang) and [str(out / "report.docx")]
    src = pathlib.Path(a.input)
    if src.suffix.lower() == ".docx" and not a.no_comments:
        copy = commented_copy(a)
        part = copy.with_name(copy.name + ".part")
        copy.unlink(missing_ok=True)  # from an earlier run
        try:
            made, lost = worddoc.annotate(src, part, au, doc, a.lang)
            if made:
                part.replace(copy)
                files.append(str(copy))
            if lost:
                print(f"{lost} places could not be marked in the copy (text boxes, for example); they are in the report")
        except Exception as e:  # an odd file costs the copy, never the audit
            print(f"no commented copy: {e if isinstance(e, worddoc.WordError) else type(e).__name__}")
        finally:
            part.unlink(missing_ok=True)
    n = {}
    for x in results:
        n[x["status"]] = n.get(x["status"], 0) + 1
    print(json.dumps({"references": len(results), "status": n, "issues": len(issues), "report": str(out / "report.md"), "word": files}))
    todo = [{"ref_id": r["id"], "status": x["status"], "query": r["title"]} for r, x in zip(doc["refs"], results)
            if x["status"] in ("NOT_FOUND", "UNVERIFIABLE", "AMBIGUOUS", "ACCESS_ERROR") and r.get("title") and r["id"] not in web_notes]
    dump(todo, out / "web_search.json")
    if todo:
        print(f"{len(todo)} entries are still open. Search the web for the titles in {out / 'web_search.json'} yourself; see references/verification-policy.md, 'Web search'")
    if cl.pending:
        dump(cl.pending, out / "pending_urls.json")
        print(f"{len(cl.pending)} URLs could not be fetched here; see {out / 'pending_urls.json'} and references/verification-policy.md, 'No network'")


def cmd_format(a):
    doc, cites, _ = load(a)
    st = styles.detect(cites, doc["refs"])
    dump({"style": st, "checked_against": a.style or st["style"], "findings": styles.validate(doc, cites, a.style or st["style"])}, a.out)


def cmd_render(a):
    doc, _, _ = load(a)
    info, entries, skipped = styles.render(doc["refs"], a.style)
    print(f"# {info['title']} (CSL updated {info['updated']}, sha256 {info['sha256'][:12]})\n")
    print("\n\n".join(s for _, s in entries))
    if skipped:
        print("\nSkipped, no title: " + ", ".join(skipped), file=sys.stderr)


def cmd_convert(a):
    src = pathlib.Path(a.input)
    if src.suffix.lower() not in (".txt", ".md"):
        sys.exit("convert works on .txt and .md. For Word, change the style in Zotero, Mendeley or EndNote, or export the text and use the result as a proposal")
    out = pathlib.Path(a.out)
    doc, cites, _ = load(a)
    r = styles.convert(doc, cites, a.style, a.i_confirm_conversion)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(r.pop("text"), encoding="utf-8")
    dump(r, str(out) + ".mapping.json")
    print(f"wrote {out} and {out}.mapping.json; {len(r['changes'])} citations, identity preserved")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Audit references: existence, metadata, retractions, citation links, format.")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_, out=None):
        p = sub.add_parser(name, help=help_)
        p.add_argument("input")
        p.add_argument("--list", action="store_true", help="the whole file is a reference list")
        p.add_argument("--refs", help="extract output with corrected fields")
        p.add_argument("--out", required=out == "required")
        p.set_defaults(fn=fn)
        return p
    add("extract", cmd_extract, "parse references and in-text citations")
    p = add("audit", cmd_audit, "full audit; writes report.md, audit.csv, audit.json", "required")
    p.add_argument("--lang", choices=("id", "en"), default="id")
    p.add_argument("--style", help="style to check against (default: detected)")
    p.add_argument("--sources", help="search order, comma separated: " + ",".join(verify.DEFAULT_SOURCES))
    p.add_argument("--manual", help="JSON records read by hand")
    p.add_argument("--scispace", help="JSON file with papers fetched through the SciSpace connector")
    p.add_argument("--web", help="JSON file with pages found by the assistant's own web search")
    p.add_argument("--claims", help="JSON claim verdicts to check")
    p.add_argument("--no-comments", action="store_true", help="do not write a commented copy of a DOCX manuscript")
    p.add_argument("--responses", help="JSON bundle of responses fetched with another tool")
    p.add_argument("--offline", action="store_true", help="use stored responses only and list what is missing")
    p.add_argument("--cache")
    p.add_argument("--timeout", type=int, default=15)
    add("format", cmd_format, "detect the style and check the format; changes nothing").add_argument("--style")
    add("render", cmd_render, "print the list in a CSL style").add_argument("--style", required=True)
    p = add("convert", cmd_convert, "write a converted copy (.txt/.md)", "required")
    p.add_argument("--style", required=True)
    p.add_argument("--i-confirm-conversion", action="store_true", help="only after the user has agreed")
    a = ap.parse_args(argv)
    protect_inputs(a)
    try:
        a.fn(a)
    except styles.StyleError as e:
        sys.exit(f"stopped: {e}")


if __name__ == "__main__":
    main()
