# Citation styles

Checking, claim support and formatting are separate steps. Formatting never changes a verdict.

## Bundled styles

Unmodified CSL files from <https://citationstyles.org/>, CC BY-SA 3.0, commit in `assets/csl/NOTICE.md`.

| `--style` | Style | In the text | Convert |
|---|---|---|---|
| `ieee` | IEEE | `[1]`, `[1]–[3]` | tested |
| `vancouver` | NLM citation-sequence | `(1–3)` | tested |
| `elsevier` | Elsevier Vancouver, used by many engineering journals | `[1–3]` | tested |
| `asme` | ASME | `[1–3]` | tested |
| `asce` | ASCE | `(Smith 2020)` | tested |
| `apa` | APA 7 | `(Smith, 2020)` | tested |
| `harvard` | Cite Them Right | `(Smith, 2020)` | tested |
| `chicago` | Chicago author-date | `(Smith 2020)` | tested |
| `nature`, `acs`, `ama` | superscript numbers | `^1–3^` | tested |
| `mla` | MLA 9 | `(Smith)` | list only (`render`) |

"Tested" means that the project's tests convert a small numeric manuscript to the style and confirm that every citation
still points at its source. It is not a certificate that every punctuation mark meets the publisher's manual. No other
CSL style was tested, apart from one synthetic journal style.

Any other journal: download its `.csl` from <https://www.zotero.org/styles> and pass the path. A dependent style only names its
parent; use the parent. "Vancouver" is a family: round brackets, square brackets or superscripts depend on the journal, so ask or
read the author guidelines. The mapping file records the CSL title, update date and SHA-256.

## Engine

`citeproc-py` (BSD-2-Clause) renders the entries. This project adds number ranges, suffix order, US punctuation inside
quotation marks, and the identity check. Its own documentation lists gaps in the CSL standard. Known effects here:

- names are not expanded to tell apart authors with the same surname; only a/b suffixes are added;
- British styles print double quotation marks;
- journal names are not abbreviated, because no abbreviation list is bundled. Check them against ISO 4 or the journal;
- existing capital letters are kept: "sentence case" styles do not lower a title typed in title case.

`citeproc-js` is more complete, but its CPAL/AGPL licence and Node.js requirement did not suit a small MIT package.

## Detection

`format` reports the most likely style, the confidence, the runner-up and mixed systems. `low` means unknown: ask the user.
It recognises ieee, vancouver, apa, harvard, asme, asce, chicago, mla, nature and acs. It does not recognise elsevier, ama or a
custom `.csl`: name those with `--style`.
Harvard and APA, or Vancouver and AMA, can look the same in a short list.

## Conversion

It works on `.txt` and `.md`, in both directions between numeric and author-year. It stops, and writes nothing, when:

- the user's consent flag is missing;
- a citation has no entry or fits several entries;
- an entry lacks author, title or year;
- a citation would point at another source or lose its page number.

A citation such as "as shown in [3]" becomes "as shown in (Chen, 2021)", which may need rewording. "Smith (2020)" becomes
"Smith [3]". Superscripts are written as `^3^`.

Word and LaTeX are not converted. A DOCX with Zotero, Mendeley or EndNote fields has to be changed in that program,
otherwise the live links are lost. For LaTeX, change the bibliography style.
