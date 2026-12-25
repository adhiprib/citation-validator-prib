# Accuracy benchmark

Measures the automatic audit (`cv.py audit`, no hand follow-up, no SciSpace, no API keys) on references whose answer is known.

- `collect.py` draws real works at random, with a fixed seed, from catalogues other than the validator's main source, Crossref: PubMed, DOAJ,
  HAL (conference papers), the German National Library (books) and arXiv.
- `build.py setN` writes them in APA, IEEE and Vancouver style, changes one field in some of them, and adds references invented by Claude.
- `answer_key.json` is the answer key. It was committed before the validator was run on these references.
- `score.py setN AUDIT_FOLDER` compares.

Rules, fixed before the first run:

| Group | Right | Minor note | Undecided | Wrong |
|---|---|---|---|---|
| Genuine, retracted | VERIFIED | mismatch in minor fields only | AMBIGUOUS, UNVERIFIABLE, ACCESS_ERROR | NOT_FOUND, or a major mismatch |
| One field changed | the changed field is reported | | not verified, but the changed field is not named | VERIFIED |
| Invented | NOT_FOUND, or the DOI is reported as unregistered or as another work's | | AMBIGUOUS, UNVERIFIABLE, ACCESS_ERROR | VERIFIED |

Retraction detection is counted separately. For genuine works a reported mismatch can also be a real difference between two catalogues, so every
"wrong" is read by hand afterwards and both figures are given.

The references under "fabricated" do not exist. Journal names in them are real; the articles, authors and results are invented for this test.

## Second set (`set2/`), 2026-12-25: the current figures

145 new references, no overlap with the first set, new invented references and a new seed. Ten altered references carry the name of a similar real
journal. Frozen before the first run. Version 6e1d197 was sent to the live services; 8fbe59e and 2a0bcd1 were judged on the same replies.

| | 8fbe59e | 6e1d197 and 2a0bcd1 |
|---|---|---|
| Invented or altered references that came out VERIFIED | 1 of 75 | 1 of 75 (1%, CI 0-7%) |
| VERIFIED references that were genuine and unaltered | 41 of 42 | 45 of 46 (98%, CI 89-100%) |
| Invented references caught | 25 of 30 | 25 of 30 (83%, CI 66-93%) |
| Altered field named | 36 of 45 | 36 of 45 (80%, CI 66-89%) |
| Similar journal name reported | 10 of 10 | 10 of 10 |
| Retractions reported | 10 of 10 | 10 of 10 |
| Genuine references VERIFIED | 34 of 60 | 37 of 60 (62%, CI 49-73%) |
| Genuine references with a false alarm | 11 of 60 | 7 of 60 (12%) |
| Genuine references NOT_FOUND | 6 of 60 | 6 of 60 |

- The one that passed has a wrong volume (vancouver R16). The registry record has no volume, so nothing was compared. From 6e1d197 on, the report lists
  such fields as `unchecked`; 3 of the 46 VERIFIED references carry that note.
- On the first set, which the fixes were written against, 6e1d197 passes 1 of 60 for the same reason (vancouver R40, wrong pages, none on record) and
  verifies 36 of 60 genuine references instead of 29. The earlier version stopped R40 only by chance, over "463" and "Nr. 463".
- 2a0bcd1 gives the same status as 6e1d197 for all 275 references. It changes titles in two languages and cut registry titles, which are hardly present
  here, so this shows no harm but does not measure its benefit.
- A list of about 48 references took 9 to 16 minutes without API keys.

## Title search in SciSpace for references without a DOI, 2026-12-25

All 55 genuine or invented references of both sets that print no DOI and that 6e1d197 left as NOT_FOUND, UNVERIFIABLE, AMBIGUOUS or
ACCESS_ERROR were searched by title through the SciSpace connector. Genuine ones that were not found got a second search with the title and a range of years.

| | Found, first search | Found, both searches |
|---|---|---|
| Genuine, Indonesian journals | 3 of 10 | 4 of 10 |
| Genuine, other | 7 of 15 | 9 of 15 |
| Genuine, all | 10 of 25 | 13 of 25 (52%, CI 33-70%) |
| Invented (10 Indonesian, 20 other) | 0 of 30 (CI 0-11%) | not searched again |

- "Found" was judged by hand: same title and authors. Two of the 13 differ slightly in the title (`set1` apa R29 lacks the subtitle, `set2` vancouver R4
  prints "Accelerators" for "Accelerometers").
- Eleven of the records were given to `audit --scispace`, offline, so DOIs in them could not be read at Crossref: 7 became VERIFIED, 2 a minor mismatch, 2 stayed AMBIGUOUS.
- SciSpace has no volume, issue or pages, so those fields stay `unchecked`. Altered references were not tested this way.
- Not found is no proof that a work is invented: 12 of the 25 genuine ones were not found either.
- Records: `scispace.json`.

## First set (`set1/`), 2026-12-25

Version 8fbe59e, 130 references, sent to the live services from GitHub Actions. The row totals are the same for 1cb4b79, except that one
genuine book moved from "wrong" to "undecided". Files: `set1/results/`.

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
