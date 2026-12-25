# Fixture provenance

| File | Kind | Source |
|---|---|---|
| `recorded_responses.json` | public | Real replies from Crossref, DataCite, Europe PMC, OpenAlex and doi.org, read on 2026-12-25 in a browser. Search lists are cut to the few rows that matter and records to the fields the code reads; `accessed` is the reading time to the nearest minute or so. The HTTP 429 from OpenAlex is real. |
| `scispace.json` | public | Real replies of the SciSpace connector's `fetch` tool, read on 2026-12-25. The abstract text (`text`) and the open-access link are left out. |
| `manuscript_ieee.md` | mixed | Synthetic text; its three references are real works. |
| `journal_custom.csl` | synthetic | Written for this project; no journal uses it. |
| `../../examples/demo_references.md` | mixed | Synthetic text. R3 (real DOI, invented title), R4 (invented work) and R10 (year and pages altered on purpose) are deliberate errors. The other entries are real works. |
| Mock replies in `test_*.py` | synthetic | Built inside the tests. |
