# Accuracy benchmark

Measures the automatic audit (`cv.py audit`, no hand follow-up, no SciSpace, no API keys) on references whose answer is known.

- `collect.py` draws real works at random, with a fixed seed, from catalogues other than the validator's main source, Crossref: PubMed, DOAJ,
  HAL (conference papers), the German National Library (books) and arXiv.
- `build.py` writes them in APA, IEEE and Vancouver style, changes one field in some of them, and adds references invented by Claude.
- `answer_key.json` is the answer key. It was committed before the validator was run on these references.
- `score.py` compares.

Rules, fixed before the first run:

| Group | Right | Minor note | Undecided | Wrong |
|---|---|---|---|---|
| Genuine, retracted | VERIFIED | mismatch in minor fields only | AMBIGUOUS, UNVERIFIABLE, ACCESS_ERROR | NOT_FOUND, or a major mismatch |
| One field changed | the changed field is reported | | not verified, but the changed field is not named | VERIFIED |
| Invented | NOT_FOUND, or the DOI is reported as unregistered or as another work's | | AMBIGUOUS, UNVERIFIABLE, ACCESS_ERROR | VERIFIED |

Retraction detection is counted separately. For genuine works a reported mismatch can also be a real difference between two catalogues, so every
"wrong" is read by hand afterwards and both figures are given.

The references under "fabricated" do not exist. Journal names in them are real; the articles, authors and results are invented for this test.

## Result, 2026-12-25

Version 8fbe59e, 130 references, sent to the live services from GitHub Actions. The row totals are the same for 1cb4b79, except that one
genuine book moved from "wrong" to "undecided". Files: `results/`.

| Group | n | Right | Minor note | Undecided | Wrong |
|---|---|---|---|---|---|
| Invented | 30 | 25 (83%, CI 66-93%) | | 5 | 0 |
| One field changed | 30 | 24 (80%, CI 63-90%) | | 6 | 0 |
| Genuine | 60 | 29 (48%, CI 36-61%) | 5 | 10 | 16 |
| Retracted | 10 | 8 | | 0 | 2 |

- None of the 60 invented or altered references was VERIFIED (95% CI 0-6%). All 37 VERIFIED references were genuine and unaltered (CI 91-100%).
- All 10 retractions were reported, and none of the 60 genuine works was called retracted. The two "wrong" ones had a false page mismatch.
- The 16 "wrong" genuine entries, read by hand: 4 citations really differ from the registry (author names or order, a shortened title), 9 are false
  alarms (8 over how the journal, publisher or conference is named, 1 author list split in the wrong place), and 3 works are in no index that answered.
- All 5 invented Indonesian references came out UNVERIFIABLE, as did 4 genuine Indonesian articles, so that status does not separate them.

Limits: small groups; the invented references were written by one model (Claude); no claim checking, no hand follow-up. OpenAlex and Semantic
Scholar refused every request without a key (HTTP 429), so Crossref and Europe PMC did nearly all the work. A first run was discarded because
three lists were sent at once and Crossref stopped answering; 38 of its 130 results were ACCESS_ERROR and still no bad reference was VERIFIED.

The validator was not changed in response to these references. After a fix that was prompted by them, measure again with a new seed.
