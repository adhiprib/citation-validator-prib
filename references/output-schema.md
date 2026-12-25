# Files and formats

`audit` writes `report.md`, `audit.csv`, `audit.json`, `cache/` and, if something could not be fetched, `pending_urls.json`.
The cache holds only service replies. Do not publish the output of a confidential manuscript.

## audit.json

```
tool, source, created
results[]   id, label, raw, status, confidence, reason, record, comparison[], mismatches[], findings[],
            evidence[] {source, family, url, accessed}, independent_families[], candidates[],
            integrity {status, notices[], checked[], note}, search_log[], parse_notes[]
issues[]    ORPHAN_CITATION, UNCITED_REFERENCE, AMBIGUOUS_CITATION, DUPLICATE_REFERENCE, POSSIBLE_VERSION_PAIR, SIMILAR_TITLE
citations[] in-text citations with location and linked ref_ids
style, format[], claims[], warnings[], notes[]
```

`comparison[]` holds `field, cited, recorded, result (ok, minor, major, n/a), note`.
`findings[]` codes: DOI_NOT_REGISTERED, IDENTIFIER_POINTS_TO_OTHER_WORK, IDENTIFIERS_DISAGREE, DOI_OTHER_AGENCY, DOI_AVAILABLE, OTHER_VERSION_EXISTS.

## --manual: records read by hand

`ref_id`, `title`, `evidence_url` (https) and `accessed` are required. Copy the other fields only if the page shows them.

```json
[{"ref_id": "R4", "source": "garuda", "evidence_url": "https://...", "accessed": "2026-12-25T04:00:00Z",
  "title": "...", "authors": [{"family": "Santoso", "given": "Budi"}], "years": [2019],
  "container": ["Jurnal ..."], "volume": "2", "issue": "1", "pages": "5-9", "doi": null}]
```

## --claims: claim verdicts to check

`source_file` is relative to the claims file and holds the text that was read. `quote` is the passage that carries the verdict.

```json
[{"location": "p. 3, para. 2", "claim": "...", "ref_id": "R1", "proposed_status": "SUPPORTED", "reason": "...",
  "direct_quote": null,
  "evidence": {"access": "fulltext", "url": "https://...", "accessed": "2026-12-25", "source_file": "R1.txt",
               "quote": "...", "page": "12"}}]
```

The result adds `status`, `changed_by_gate`, `gate_notes`, `direct_quote_check`, `confidence` and `confidence_reason`.

## --responses

See "No network" in `verification-policy.md`.
