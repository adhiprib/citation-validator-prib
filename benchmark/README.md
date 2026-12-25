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

## Second set (`set2/`), 2026-12-25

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

## Sixth set (`set6/`), 2026-12-25: the current figures, version 1.1.0

The released version 1.1.0 (tag `v1.1.0`, commit 5a6b1e3), new draw (seed 20261230), new invented references, no overlap with the earlier sets, answer keys
committed before the run. 145 references put together like the fifth set, and 63 for single rules.

| | set6, v1.1.0 | set5, 11456c6 |
|---|---|---|
| Invented or altered references that came out VERIFIED | 0 of 73 (CI 0-5%) | 0 of 75 |
| VERIFIED references that were genuine and unaltered | 57 of 57 (CI 94-100%) | 56 of 56 |
| Invented references caught | 25 of 30 (83%, CI 66-93%) | 25 of 30 |
| Altered field named | 36 of 43 (84%, CI 70-92%) | 40 of 45 |
| Retractions reported | 10 of 10 | 10 of 10 |
| Genuine references VERIFIED | 49 of 60 (82%, CI 70-89%) | 46 of 60 |
| Genuine references with a major mismatch | 2 of 60 | 6 of 60 |
| Genuine references NOT_FOUND | 3 of 60 | 2 of 60 |

**Two references were left out after the run.** vancouver R4 and R38 came out VERIFIED and were listed as altered, which would have made it 2 of 75. On reading them, both
turned out to be unaltered: `build.py` drew a donor without a DOI for one and a donor from the same journal for the other. The reasons are in
`set6/corrections.json`; the answer key is unchanged. The altered references of the sets 1, 2 and 5 were checked for the same fault and have none. `build.py` now
prevents it for later sets.

- The 5 invented references that were not caught are again the 5 Indonesian ones; they stay UNVERIFIABLE.
- The 7 altered references whose field was not named are AMBIGUOUS.
- All 10 retractions are reported; two of these papers also carry a major mismatch.
- Replayed on the replies stored for set5, v1.1.0 verifies 50 of 60 genuine references and passes 0 of 75 bad ones.
- The lists took about 3 to 4 minutes each this time.

Rules for single cases: **9 of the 35 faulty references came out VERIFIED**, the same number as for 11456c6, again all with medium confidence and the wrong field named as
not checked. They are 6 of 8 wrong journal names whose record has the journal in another script, and 3 of 9 wrong event names in a proceedings series. Wrong
article numbers are now all reported (8 of 8; 11456c6: 6 of 8). Mixed titles 5 of 5 not VERIFIED; cut title with a wrong DOI 3 of 5 reported and 2 AMBIGUOUS, as those DOIs are not at Crossref or
DataCite. Genuine papers from a proceedings series do worse: 5 of 9 get a major mismatch.

## Fifth set (`set5/`), 2026-12-25

Version 11456c6 (feature/word-output), new draw (seed 20261229), new invented references, no overlap with the earlier sets, answer keys committed before the run.
145 references put together like the second set, and 62 for single rules.

| 145 references | set5, 11456c6 | set2, 6e1d197 |
|---|---|---|
| Invented or altered references that came out VERIFIED | 0 of 75 (CI 0-5%) | 1 of 75 |
| Invented references caught | 25 of 30 (83%, CI 66-93%) | 25 of 30 |
| Altered field named | 40 of 45 (89%, CI 77-95%) | 36 of 45 |
| Similar journal name reported | 10 of 10 | 10 of 10 |
| Retractions reported | 10 of 10 | 10 of 10 |
| Genuine references VERIFIED | 46 of 60 (77%, CI 65-86%) | 37 of 60 |
| Genuine references with a major mismatch | 6 of 60 | 7 of 60 |
| Genuine references NOT_FOUND | 2 of 60 | 6 of 60 |

The two columns are different draws, so part of the difference is chance. On the replies stored for set2, 13e4e60 verifies 42 of 60.

- The 5 invented references that were not caught are again the 5 Indonesian ones; they stay UNVERIFIABLE.
- 5 of the 6 major mismatches have one cause: the OpenAlex record gives "HAL", the archive, as the journal, and it is compared with the conference name.
- `ieee` R22 was drawn as genuine from the catalogue. It was retracted in 2022, and the validator reports that.
- 22 of the 56 VERIFIED references carry a note that a field could not be compared.
- Altered articles now include article numbers, because the draw had too few page ranges.

| 62 references for single rules (`build_rules.py`) | n | VERIFIED | As expected |
|---|---|---|---|
| Wrong article number, no issue | 8 | 2 | 6 |
| Wrong event name, paper in a proceedings series | 9 | 3 | 9 |
| Wrong journal, record's journal in another script | 8 | 4 | 8 |
| Cut title, DOI of another work | 5 | 0 | 5 |
| Two titles mixed, no DOI | 5 | 0 | 5 |
| Right article number, no issue | 6 | 5 | 6 |
| Right event name, paper in a proceedings series | 9 | 3 | 7 |
| Right journal in another script | 7 | 6 | 6 |
| Cut title, right DOI | 5 | 0 | 5 |

**9 of the 35 faulty references here came out VERIFIED.** All 9 have medium confidence and name the wrong field as not checked. "As expected" accepts that for event
and journal names, as written down before the run. A reader who looks only at the status misses them.

## References without a DOI: DOAJ and web search (`set3/`), 2026-12-25

Version c0e9bd1 (feature/word-output). 60 new references in APA style without a DOI, all Indonesian: 22 genuine, 8 with one altered field, 30 invented.
The 30 real articles were drawn at random from the OAI-PMH feeds of 14 university hosts (`collect_oai.py`), not from DOAJ. Frozen before the first run.

| | Indexes without DOAJ | With DOAJ | With web search |
|---|---|---|---|
| Invented references VERIFIED | 0 of 30 | 0 of 30 | 0 of 30 (CI 0-11%) |
| Altered references VERIFIED | 0 of 8 | 0 of 8 | 0 of 8 (CI 0-32%) |
| Altered field named | 3 of 8 | 3 of 8 | 3 of 8 |
| Genuine references VERIFIED | 5 of 22 | 7 of 22 (32%, CI 16-53%) | 15 of 22 (68%, CI 47-84%) |
| Genuine references NOT_FOUND | 2 of 22 | 2 of 22 | 0 of 22 |

- Web search: `references/verification-policy.md`, "Web search", followed by Claude with its own search and page reading tools. The page of the work was
  found for 29 of the 30 real articles and for none of the 30 invented ones. "With web search" leaves DOAJ out; both together give the same totals (`web_and_doaj`).
- Five invented references were also given the page of the most similar real article (`web_near.json`). None became VERIFIED.
- The page tool shortened or paraphrased titles longer than 125 characters. For those pages it was asked again for the title in parts. Three titles (R5, R51, R59)
  were still incomplete or had labels in them and stayed AMBIGUOUS. With "one part per line, nothing left out, no labels" they were complete, and 18 of 22
  genuine references became VERIFIED (82%, CI 61-93%; `web_full_titles`). That prompt was written after the first result was seen.
- The other four: page not found (R33), page shows only the English title (R53, R60), title differs on the page (R50).
- The 5 altered references that were not named stayed AMBIGUOUS: wrong first author or wrong year, one with a slightly different title.
- Limits: the searches were done by the Claude that knew the answer key, by a fixed procedure; only Indonesian articles that have a journal website; small groups.

## Titles, journal names, article numbers and event names (`set4/`), 2026-12-25

Version c0e9bd1, 54 references from a new draw (seed 20261228), written by `set4/build.py` with the expected result per group, before the run. Output: `set4/results/`.

| Group | As expected | Otherwise |
|---|---|---|
| Cut title, right DOI | 3 of 6 | 1 called another work (record only in Russian); 2 AMBIGUOUS, DOI not at Crossref or DataCite |
| Cut title, DOI of another work | 5 of 6 | 1 AMBIGUOUS, DOI at mEDRA |
| Two titles mixed, no DOI | 6 of 6 not VERIFIED | |
| Halves of a title swapped, no DOI | 6 of 6 not VERIFIED | |
| Wrong article number | 3 of 6 | **1 VERIFIED**, 2 without a word about the number |
| Right article number | 5 of 6 VERIFIED | 1 minor author note |
| Article number written as a page range | 6 of 6 no major mismatch | |
| Journal name left out | 6 of 6 noted in the format check | `score.py` looks at the findings only and prints 0 |
| Proceedings paper, wrong event name | 3 of 3 container reported | |
| Proceedings paper, right event name | 0 of 3 | 3 major mismatches: series name, page notation, author order in the record |

The wrong article numbers passed because "25, 101058" (volume without an issue, then an article number) was not parsed at all and the report did not say so.
The journal name was also reported missing for three entries whose journal name is printed in Cyrillic or Persian script.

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
