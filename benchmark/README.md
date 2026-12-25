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
