# Citation Validator PRIB

> **Found this useful?** Support its development on [SociaBuzz](https://sociabuzz.com/adhiprib/tribe).

[Bahasa Indonesia](README.id.md)

An agent skill that checks references by evidence: whether each work exists, whether its metadata is right, whether it was
retracted, whether citations and reference list match, and whether the citation style is consistent. It works with Claude,
is prepared for ChatGPT Skills, and also runs as a plain command-line tool.

Language models can write references that look real and are not. This tool never marks a reference as verified from memory.
Every positive result carries a link to the record and the date it was read.

## Who it is for

This is a validator, not a literature search tool. It checks references that are already in a text. It does not look for new papers
or recommend what to cite. It is useful for:

- **Lecturers, supervisors and reviewers** who check the references in someone else's thesis, paper or proposal.
- **Anyone who doubts the sources in AI-generated text** and wants to know whether they exist and say what is claimed.

Treat the results as evidence to look at, and open the linked records before you accuse anyone of inventing a reference.
See [How far to trust the results](#how-far-to-trust-the-results) and [Limits](#limits).

## Example

`examples/demo_references.md` holds eleven references. Three contain deliberate errors. The result, from replies recorded
on 25 December 2026 (full report in [`examples/report_en.md`](examples/report_en.md)):

| Reference | Result | Why |
|---|---|---|
| LeCun 2015, "Deep learning" | VERIFIED | all fields agree |
| Khakim 2015, Indonesian journal, no DOI given | VERIFIED | found by title; the DOI is proposed |
| Real DOI with an invented title | METADATA_MISMATCH | the DOI belongs to "Deep learning" |
| Invented article with an invented DOI | NOT_FOUND | doi.org has no such DOI |
| Wakefield 1998 | VERIFIED, RETRACTED | the paper exists and was retracted in 2010 |
| Wolfe-Simon 2011 | VERIFIED, RETRACTED | retracted in 2025 |
| Vaswani 2017, arXiv | VERIFIED | through DataCite |
| Incropera 2007, textbook | ACCESS_ERROR | Open Library could not be reached in that session |
| Indonesian law no. 10/1997 | UNVERIFIABLE | laws are not in these indexes |
| Dibyo, wrong year and pages | METADATA_MISMATCH | both fields are named, with the recorded values |
| Parkevich 2018 | VERIFIED, CORRECTED | a correction was published in 2019 |

## How far to trust the results

**VERIFIED can be trusted fairly well. Any other status means "check this by hand", not "this is fake".**

We tested the automatic audit on 145 references with known answers on 25 December 2026, with the released version 1.1.0.
None of the references had been used to improve the code:

| What was tested | Result | 95% confidence interval |
|---|---|---|
| Invented or altered references that passed as VERIFIED | 0 of 73 | 0-5% |
| VERIFIED results that were correct | 57 of 57 | 94-100% |
| Invented references that were caught | 25 of 30 (83%) | 66-93% |
| Altered references where the changed field was named | 36 of 43 (84%) | 70-92% |
| Retracted papers that were reported | 10 of 10 | 72-100% |
| Genuine references that came out VERIFIED | 49 of 60 (82%) | 70-89% |

Two references that were meant to be altered came out VERIFIED. On reading them, our test script had left every field correct, so we
left both out after the run. That is why the table says 73 and 43 instead of 75 and 45. The reasons are in the benchmark folder.

**The 0 of 73 is not a guarantee.** In a second test with 35 faulty references that we made hard on purpose, 9 came out VERIFIED: 6 with a
wrong journal whose recorded name is in another script, and 3 with a wrong conference name. In all 9 the report named the wrong field as
"not confirmed by the record", so read that note as well as the status.

What each status means for you:

| Status | What to do |
|---|---|
| VERIFIED | The work exists and the compared metadata agree. A field that the record lacks, often the pages, is not compared. The report names it as "not confirmed by the record"; look at it yourself. Whether it supports the claim is a separate check. |
| METADATA_MISMATCH | Compare the named fields with the linked record. In the test, 2 of the 60 genuine references were flagged by mistake. Conference papers do worse: in the harder test, 5 of 9 genuine papers from a proceedings series were flagged. |
| NOT_FOUND | Search by hand before you conclude anything. The work may be missing from these indexes, as 3 of the 60 genuine references were. |
| AMBIGUOUS, UNVERIFIABLE, ACCESS_ERROR | No verdict. Check it yourself or run the audit again later. |

- **Indonesian articles without a DOI:** the indexes alone often cannot settle these. In a separate test of 60, 7 of 22 genuine
  references came out VERIFIED from the indexes, and 15 of 22 after the assistant had also searched the web. None of the 30 invented
  ones and none of the 8 altered ones did. Without web search most of them stay UNVERIFIABLE; look those up in GARUDA.
- **Limits of the test:** the groups are small, and one model (Claude) wrote all the invented references. Claim checking, SciSpace
  and follow-up by hand were not part of the main test, and without a key OpenAlex and Semantic Scholar refused many requests. Your field may give other figures.
- **Time:** a list of about 48 references took between 3 and 16 minutes without API keys, depending on how fast the sources answer.

Method, reference lists and answer key: [`benchmark/`](https://github.com/adhiprib/citation-validator-prib/tree/benchmark/accuracy/benchmark).

## Install

### Claude (web or desktop app)

Claude now lists skills under **Plugins**, so this skill is uploaded as a plugin.

1. Download `citation-validator-prib.zip` from the releases page. Do not unzip it.
2. In Claude, open **Settings** and choose **Plugins**.
3. Scroll to the bottom of the list and click **Find and add more plugins**. You can also go straight to
   <https://claude.ai/plugins>.
4. Click **Add**, then **Upload plugin**, and choose the ZIP file.
5. The skill now appears under **Your plugins**. Start a new chat and ask: "Check the references in this manuscript."

Skills need code execution: **Settings > Capabilities**, "Create and edit files". If your sidebar still shows **Customize**, use
**Customize > Skills > + > Create skill > Upload a skill**. If there is no upload option on a Team or Enterprise plan, an owner may
have turned it off. Menu names change; [Claude's help page](https://support.claude.com/en/articles/12512180-use-skills-in-claude)
has the current ones (last checked on 25 December 2026).

### Claude Code

Copy the folder to `~/.claude/skills/citation-validator-prib`.

### ChatGPT

**In a chat (worked on a Plus account, 25 December 2026).** Attach `citation-validator-prib.zip` to a new chat and ask: "Inspect this
skill, adapt it if needed, and install it." ChatGPT added interface metadata and installed it. Check that the skill is listed under
**Installed**.

**From the menu (not tested by us).** OpenAI's help page names only Business, Enterprise, Healthcare and Edu for skills, so your
account may not show this menu. In a workspace, an administrator can turn uploads off.

1. Download `skill.zip` from the releases page. It has the same content as the Claude package plus `agents/openai.yaml`.
2. In ChatGPT, open **Plugins** in the sidebar and choose the **Skills** tab.
3. Click **Add**, then **Upload from your computer**, and choose the ZIP file.
4. Wait for the scan. **Needs Review** means there is information to read first. A **Blocked** skill cannot be used.
5. Start a new chat and try the bundled sample: "Use Citation Validator PRIB offline to extract the references in
   `tests/fixtures/manuscript_ieee.md` and check their style." It should find 3 references, 7 citation groups and IEEE style.

The menu steps follow [OpenAI's help page](https://help.openai.com/en/articles/20001066-skills-in-chatgpt), read on 25 December 2026.
Menu names can differ between accounts. If ChatGPT's sandbox has no internet access, DOI checks need replies from a browser.

### Command line

Python 3.10 or later. Citation style output needs `citeproc-py`, which needs Python 3.11 or later.

```bash
pip install -r requirements.txt        # pypdf for PDF input, citeproc-py for style output
python scripts/cv.py audit paper.docx --out audit --lang en
```

The audit itself uses only the Python standard library.

## Use

Ask in plain words:

- "Check whether the references in this manuscript are real."
- "Were any of these papers retracted?"
- "Do my citations match my reference list?"
- "Convert this from APA to IEEE."

Or run a command:

| Command | What it does |
|---|---|
| `cv.py extract FILE` | shows the parsed references and citations |
| `cv.py audit FILE --out DIR` | full audit; writes a short Word report (`report.docx`), the full `report.md`, `audit.csv`, `audit.json`, and for a .docx manuscript a copy with comments at the problems |
| `cv.py format FILE [--style ieee]` | lists style problems, changes nothing |
| `cv.py render FILE --style asme` | prints the list in another style |
| `cv.py convert FILE --style ieee --out NEW.md --i-confirm-conversion` | writes a converted copy and an old-to-new mapping |

Input: `.txt`, `.md`, `.docx`, `.pdf`, `.bib`, `.ris`, CSL `.json`. Styles: IEEE, Vancouver, Elsevier numeric, ASME, ASCE, APA 7,
Harvard, Chicago, Nature, ACS, AMA, MLA (list only), or any `.csl` file.

## Access and keys

No key is required. These environment variables help with long lists:

| Variable | Effect |
|---|---|
| `CVP_MAILTO` | your email address, for Crossref's faster pool |
| `OPENALEX_API_KEY` | OpenAlex refused nearly all searches without a key in our tests (HTTP 429) |
| `S2_API_KEY` | Semantic Scholar refused all searches without a key in our tests (HTTP 429) |
| `NCBI_API_KEY` | higher limit for PubMed |

If the assistant's sandbox has no internet access, the tool lists the URLs it needs and accepts the replies from a browser.
If the [SciSpace connector](https://claude.com/marketplace/connectors/scispace) is connected, the assistant also searches there for
entries that the other services could not settle. It is optional.
For entries that are still open, above all articles without a DOI, the assistant searches the web by title with its own search tool,
opens the journal, GARUDA or repository page, and the script compares that page with the citation. You do not have to open links yourself.
This needs an assistant with web search, and a page that is not online cannot be found. Google Scholar is not used: it has no API.
Hosts: `api.crossref.org`, `doi.org`, `api.datacite.org`, `api.openalex.org`, `eutils.ncbi.nlm.nih.gov`, `www.ebi.ac.uk`,
`api.semanticscholar.org`, `export.arxiv.org`, `openlibrary.org`, `doaj.org`.

The script does not upload your manuscript. It sends titles, first authors, years and identifiers to the services above. An
entry without a readable title is not searched. A title that was parsed wrongly is sent as parsed, so check the parsed references
(`cv.py extract`) before you audit confidential work. With `--offline` the script sends nothing. If you use an online assistant such
as Claude or ChatGPT, the file you attach is processed by that assistant's provider.

## Limits

- NOT_FOUND does not prove that a reference was invented, and NO_NOTICE_FOUND does not prove that a paper was never retracted.
- Reference lists from PDFs and unusual styles can be parsed wrongly. Check the parsed fields.
- GARUDA has no public API that we could find. Its pages are reached only through the assistant's web search.
- For claims, the tool proves that a passage exists in the source. Whether it supports the claim is a human judgement.
- The original Word manuscript is never changed. Comments go into a copy, where live Zotero or Mendeley fields stay intact.

## Tests

```bash
pip install pytest && python -m pytest tests          # 335 tests, no network
python tests/live_check.py                            # real services
```

All 335 offline tests pass. The live check ran on GitHub Actions on 25 December 2026: all ten expected results matched.
The replies used in the example were read in a browser. In the live check, the textbook (Incropera 2007) came out as
METADATA_MISMATCH because Open Library lists only two of its four authors and the year 2006, so check book results by hand.
OpenAlex refused part of the searches without a key, in some runs nearly all; Semantic Scholar refused all of them. PubMed has been tested with mock
replies only. See [`docs/AUDIT.md`](docs/AUDIT.md) for the review of seven related
projects and the design decisions.

## Credits

No code was copied from the projects reviewed in [`docs/AUDIT.md`](docs/AUDIT.md). This project does build on other people's work:

| Work | How it is used | Licence |
|---|---|---|
| [CSL styles](https://github.com/citation-style-language/styles), Citation Style Language project and the authors named in each file | twelve style files bundled unmodified in `assets/csl` | CC BY-SA 3.0 |
| [citeproc-py](https://github.com/citeproc-py/citeproc-py) | optional dependency that formats references; not bundled | BSD-2-Clause-Views |
| [pypdf](https://github.com/py-pdf/pypdf) | optional dependency that reads PDF files; not bundled | BSD-3-Clause |
| [ref-verify](https://github.com/Moonweave-Research/ref-verify), Moonweave-Research | idea: keep "not confirmed" apart from "wrong" | MIT |
| [citation_verification](https://github.com/Agents4Academia-AI/citation_verification), Agents4Academia-AI | idea: quoted evidence for each claim | MIT |

Five more projects were read for comparison: [CiteCheck](https://github.com/color4-alt/CiteCheck),
[citation-verification-skill](https://github.com/SteadfastAsArt/citation-verification-skill),
[skillz](https://github.com/jkitchin/skillz), [verify-references](https://github.com/leondebeer/verify-references) and
[refchecker](https://github.com/markrussinovich/refchecker). Thanks to their authors, and to the open services that answer the
queries: Crossref, DataCite, PubMed, Europe PMC, OpenAlex, Semantic Scholar, arXiv, Open Library, DOAJ and SciSpace.

## Licence

Code and text: MIT. CSL styles in `assets/csl`: CC BY-SA 3.0, from the [Citation Style Language project](https://citationstyles.org/).
