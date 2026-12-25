# Files and formats

`audit` writes `report.docx`, `report.md`, `audit.csv`, `audit.json`, `cache/` and, if something could not be fetched, `pending_urls.json`.
`web_search.json` lists the open entries whose titles the assistant should search on the web.
For a .docx manuscript it also writes a commented copy, unless `--no-comments` is given. The copy is the original with comment marks
inserted: text, layout and citation fields stay as they are, and existing comments are kept. Zotero and Mendeley rewrite
the bibliography and would delete comments inside it, so a comment on such an entry stands at its first citation in the text.
Text boxes cannot carry comments; the command says how many places were left out, and the report lists them.
The cache holds only service replies. Do not publish the output of a confidential manuscript.

## audit.json

```
tool, source, created
results[]   id, label, raw, status, confidence, reason, record, comparison[], mismatches[], unchecked[], unread[], findings[],
            evidence[] {source, family, url, accessed}, independent_families[], candidates[],
            integrity {status, notices[], checked[], note}, search_log[], parse_notes[]
issues[]    ORPHAN_CITATION, UNCITED_REFERENCE, AMBIGUOUS_CITATION, DUPLICATE_REFERENCE, POSSIBLE_VERSION_PAIR, SIMILAR_TITLE,
            SAME_TITLE_OTHER_AUTHORS, NAME_NUMBER_MISMATCH, TYPED_NUMBER, NOT_AN_AUTHOR
citations[] in-text citations with location and linked ref_ids
style, format[], claims[], warnings[], notes[]
```

`unchecked[]` names the fields that the citation gives and the record lacks or does not confirm (`container` under a slightly different name, `bracket_title` for a second title in square brackets). `unread[]` names volume and pages when the record has them and none could be read in the entry.
`comparison[]` holds `field, cited, recorded, result (ok, minor, major, n/a), note`.
`findings[]` codes: DOI_NOT_REGISTERED, IDENTIFIER_POINTS_TO_OTHER_WORK, IDENTIFIERS_DISAGREE, DOI_OTHER_AGENCY, DOI_AVAILABLE, OTHER_VERSION_EXISTS, UNCONFIRMED_SUBTITLE,
RECORD_TITLE_CUT, RECORD_IS_A_SET, TITLE_IN_OTHER_LANGUAGE, CANDIDATE_HAS_NOTICE.
`format[]` has `NO_CONTAINER` for an article entry without a readable journal or proceedings name. Theses and reports are left out.

| Issue | Meaning |
|---|---|
| NAME_NUMBER_MISMATCH | The sentence names a researcher, but the number leads to an entry by other people. "In the same sentence" is a weaker lead than "at [9]". Read the sentence. It is dropped when the matched record names that researcher, because then the entry is wrong. |
| TYPED_NUMBER | DOCX only: the number is plain text while the document uses a reference manager, so it does not renumber. |
| SAME_TITLE_OTHER_AUTHORS | Two entries share a title but not the first author. One of them is probably wrong. |
| NOT_AN_AUTHOR | A membership grade such as "S. Member" or "IEEE" stands in the author list. |

## --manual: records read by hand

`ref_id`, `title`, `evidence_url` (https) and `accessed` are required. Copy the other fields only if the page shows them.

```json
[{"ref_id": "R4", "source": "garuda", "evidence_url": "https://...", "accessed": "2026-12-25T04:00:00Z",
  "title": "...", "authors": [{"family": "Santoso", "given": "Budi"}], "years": [2019],
  "container": ["Jurnal ..."], "volume": "2", "issue": "1", "pages": "5-9", "doi": null}]
```

## --scispace: papers fetched through the SciSpace connector

`paper` is the reply of the connector's `fetch` tool; `text` may be left out. See "SciSpace" in `verification-policy.md`.

```json
[{"ref_id": "R2", "accessed": "2026-12-25T06:00:00Z",
  "paper": {"title": "...", "url": "https://scispace.com/papers/...", "metadata": {"authors": ["..."], "year": 2015, "doi": "..."}}}]
```

## --web: pages found by the assistant's web search

`page_kind` is journal, index, repository, publisher, library or official. See "Web search" in `verification-policy.md`.

```json
[{"ref_id": "R3", "evidence_url": "https://...", "accessed": "2026-12-25T06:00:00Z", "page_kind": "index",
  "page_text": "text of the page, starting at the title", "title": "...", "authors": [{"family": "Santoso", "given": "Budi"}],
  "years": [2019], "container": ["Jurnal ..."], "volume": "2", "issue": "1", "pages": "5-9", "doi": null},
 {"ref_id": "R7", "accessed": "2026-12-25T06:00:00Z", "result": "none"}]
```

## --claims: claim verdicts to check

`source_file` is relative to the claims file and holds the text that was read. `quote` is the passage that carries the verdict.

```json
[{"location": "p. 3, para. 2", "claim": "...", "ref_id": "R1", "proposed_status": "SUPPORTED", "reason": "...",
  "direct_quote": null,
  "evidence": {"access": "fulltext", "url": "https://...", "accessed": "2026-12-25", "source_file": "R1.txt",
               "quote": "...", "page": "12"}}]
```

The result adds `status`, `checks` (passage, source_identity, meaning), `changed_by_gate`, `gate_notes`, `direct_quote_check`, `confidence` and `confidence_reason`.

## --responses

See "No network" in `verification-policy.md`.
