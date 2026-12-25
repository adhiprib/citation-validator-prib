# Review of related projects and design decisions

Read on 25 December 2026 at the commits below. The code was read, not run, and the test functions were counted, not executed.

| Project (commit) | Licence | What it does well | Gaps for our purpose | Tests |
|---|---|---|---|---|
| [color4-alt/CiteCheck](https://github.com/color4-alt/CiteCheck) (`fae7888`) | MIT | One dependency; LaTeX and PDF; many indexes | Requests Google Scholar result pages directly; no retraction check in the code | 48 |
| [Agents4Academia-AI/citation_verification](https://github.com/Agents4Academia-AI/citation_verification) (`f99034b`) | MIT | One record per claim and citation, with a quoted justification | Large (38,000 lines); claim checks need a model backend; no retraction check in the code | 604 |
| [SteadfastAsArt/citation-verification-skill](https://github.com/SteadfastAsArt/citation-verification-skill) (`4f88c05`) | MIT | Graded evidence instead of yes or no | 136 lines of Python; relies on an external `paper-ladder` package | 0 |
| [Moonweave-Research/ref-verify](https://github.com/Moonweave-Research/ref-verify) (`e713815`) | MIT | No dependencies; honest UNVERIFIED status; retractions; published benchmarks | Built around Crossref; no style conversion | 400 |
| [jkitchin/skillz, citation-verifier](https://github.com/jkitchin/skillz) (`4775fee`) | MIT | Clear instructions for several identifier types | Instructions only, no code; the outcome depends on the assistant | 0 for this skill |
| [leondebeer/verify-references](https://github.com/leondebeer/verify-references) (`f1e43f8`) | MIT | Small; DOCX output; keeps judgement calls apart | APA 7 only; no retraction check in the code | 15 |
| [markrussinovich/refchecker](https://github.com/markrussinovich/refchecker) (`61d9a61`) | MIT | Broadest: many indexes, web interface, retractions, bulk scans | Application with many dependencies (126,000 lines); its deep checks need a model API key | 1,997 |

None of the seven covers Indonesian sources or CSL conversion. A pattern scan for shell execution, `eval`, disabled TLS checks
and pickles found nothing alarming in the citation code. That scan is not a security audit.

Formatting engines:

| Engine | Licence | Decision |
|---|---|---|
| [citeproc-py](https://github.com/citeproc-py/citeproc-py) (`ea8bfef`) | BSD-2-Clause | Used as an optional dependency. Its README reports about 60% of the CSL test suite passing, so gaps are listed in `references/citation-styles.md`. |
| [citeproc-js](https://github.com/Juris-M/citeproc-js) (`faa2816`) | CPAL or AGPL | Not used: licence terms and Node.js. |
| [CSL styles](https://github.com/citation-style-language/styles) (`e49c8ee`) | CC BY-SA 3.0 | Twelve files bundled unmodified, with a notice. |

## Decisions

1. **Own implementation.** The required statuses, replay of recorded replies, style conversion and Indonesian cases cut
   across all candidates. ref-verify was the nearest base, but most of it would have been replaced. No code was copied. Its
   separation of "not confirmed" from "wrong", and Agents4Academia's quoted evidence per claim, influenced the design.
2. **Standard library for the audit.** Assistant sandboxes often cannot install packages.
3. **Network failure is an exception, not an empty result.** It can therefore never become NOT_FOUND.
4. **Replies can come from a browser.** Many sandboxes block the services. Recorded replies go through the same comparison.
5. **Twenty rows per Crossref search.** With real data, a search for the retracted paper by Wolfe-Simon et al. returned the
   paper in 13th place, behind published comments with nearly the same title. Six rows missed it.
6. **Claim verdicts are gated.** The assistant judges; the tool rejects a verdict whose passage is not in the stored source text.
7. **Conversion proves itself.** The new text is parsed again, and nothing is written if a citation leads elsewhere.

## Service terms checked in December 2026

- Crossref: 5 requests per interval and one at a time in the public pool, 10 and three at a time with an email address
  ([documentation](https://crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/)).
- OpenAlex: a small daily allowance without a key and a larger free one with a key
  ([documentation](https://developers.openalex.org/guides/authentication)). Anonymous searches were refused with HTTP 429 in our session.
- ChatGPT Skills: `name` and `description` in SKILL.md, optional `agents/openai.yaml`
  ([documentation](https://learn.chatgpt.com/docs/build-skills)). The pages we read give no rules for ZIP uploads.
