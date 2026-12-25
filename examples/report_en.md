# Reference audit report

- Source: demo\_references.md
- Created: 2026-12-25T04:43:38Z

## Summary

References: 11

| Bibliographic status | n |
|---|---|
| VERIFIED | 6 |
| METADATA_MISMATCH | 2 |
| NOT_FOUND | 1 |
| UNVERIFIABLE | 1 |
| ACCESS_ERROR | 1 |

| Integrity status | n |
|---|---|
| RETRACTED | 2 |
| CORRECTED | 1 |
| NO_NOTICE_FOUND | 3 |
| UNKNOWN | 5 |

Detected style: apa (confidence: high). apa patterns fit 1.00, asce 0.55

## Critical findings

- **R3** IDENTIFIER_POINTS_TO_OTHER_WORK: 10.1038/nature14539 belongs to: Deep learning <https://api.crossref.org/works/10.1038/nature14539>
- **R4** DOI_NOT_REGISTERED: doi.org has no DOI 10.1234/fake.2020.001 <https://doi.org/ra/10.1234/fake.2020.001>
- **R4** NOT_FOUND: No match in: crossref (search), europepmc (search). Not found is not the same as fabricated; the printed DOI is not registered either
- **R5** RETRACTED: correction <https://doi.org/10.1016/s0140-6736(04)15715-2> (2004-03-06); retraction <https://doi.org/10.1016/s0140-6736(10)60175-4> (2010-02-06)
- **R6** RETRACTED: expression\_of\_concern <https://doi.org/10.1126/science.1208877> (2011-06-03); retraction <https://doi.org/10.1126/science.adu5488> (2025-07-24)

## Citation consistency

- AMBIGUOUS_CITATION (C1): LeCun et al. 2015 fits R1, R3
- ORPHAN_CITATION (C9): Santoso 2021 has no entry in the reference list
- UNCITED_REFERENCE (R4): in the list but never cited in the text
- UNCITED_REFERENCE (R11): in the list but never cited in the text
- DUPLICATE_REFERENCE (R3): same DOI as R1

## Format check

- NOT_ALPHABETICAL: out of alphabetical order at: R2, R7, R8, R10
- SUFFIX_NEEDED: R1, R3 share authors and year 2015: add a/b suffixes
- ENTRY_UNLIKE_STYLE: R9 does not look like apa

## Reference table

| ID | Original reference | Status | Confidence | Metadata on record | Differences | Evidence | Accessed | Integrity | Recommendation |
|---|---|---|---|---|---|---|---|---|---|
| R1 | LeCun, Y., Bengio, Y., &amp; Hinton, G. (2015). Deep learning. \*Nature\*, \*521\*(7553), 436–444. https://doi.org/10.1038/nature14539 | VERIFIED | high | LeCun, Bengio, Hinton. (2015). Deep learning. Nature. 521(7553). 436-444. doi:10.1038/nature14539 |  | <https://api.crossref.org/works/10.1038/nature14539> | 2026-12-25 | NO_NOTICE_FOUND | No change needed. |
| R2 | Khakim, A. (2015). Analisis keselamatan termohidrolik bulk shielding reaktor Kartini. \*Jurnal Teknologi Reaktor Nuklir Tri Dasa Mega\*, \*17\*(3), 115–126. | VERIFIED | high | Khakim. (2015). ANALISIS KESELAMATAN TERMOHIDROLIK BULK SHIELDING REAKTOR KARTINI. Jurnal Teknologi Reaktor Nuklir Tri Dasa Mega. 17(3). 115-126. doi:10.17146/tdm.2015.17.3.2321 |  | <https://api.crossref.org/works/10.17146/tdm.2015.17.3.2321> | 2026-12-25 | NO_NOTICE_FOUND | No change needed. |
| R3 | LeCun, Y., Bengio, Y., &amp; Hinton, G. (2015). Convolutional networks for reactor core monitoring. \*Nature\*, \*521\*(7553), 436–444. https://doi.org/10.1038/nature14539 | METADATA_MISMATCH | high |  |  |  |  | UNKNOWN | Compare with the source and correct. |
| R4 | Pranowo, B., &amp; Whitfield, R. (2020). Quantum neutron lattices for self-healing reactor vessels. \*Journal of Imaginary Reactor Studies\*, \*4\*(2), 11–29. https://doi.org/10.1234/fake.2020.001 | NOT_FOUND | low |  |  |  |  | UNKNOWN | Look for the original document. Not proof of fabrication. |
| R5 | Wakefield, A. J., Murch, S. H., Anthony, A., et al. (1998). Ileal-lymphoid-nodular hyperplasia, non-specific colitis, and pervasive developmental disorder in children. \*The Lancet\*, \*351\*(9103), 637–641. https://doi.org/10.1016/S0140-6736(97)11096-0 | VERIFIED | high | Wakefield, Murch, Anthony et al. (1998). RETRACTED: Ileal-lymphoid-nodular hyperplasia, non-specific colitis, and pervasive developmental disorder in children. The Lancet. 351(9103). 637-641. doi:10.1016/s0140-6736(97)11096-0 |  | <https://api.crossref.org/works/10.1016/s0140-6736%2897%2911096-0> | 2026-12-25 | RETRACTED | Do not use as support; read the retraction notice. |
| R6 | Wolfe-Simon, F., Switzer Blum, J., Kulp, T. R., et al. (2011). A bacterium that can grow by using arsenic instead of phosphorus. \*Science\*, \*332\*(6034), 1163–1166. | VERIFIED | high | Wolfe-Simon, Blum, Kulp et al. (2011). RETRACTED: A Bacterium That Can Grow by Using Arsenic Instead of Phosphorus. Science. 332(6034). 1163-1166. doi:10.1126/science.1197258 |  | <https://api.crossref.org/works/10.1126/science.1197258> | 2026-12-25 | RETRACTED | Do not use as support; read the retraction notice. |
| R7 | Vaswani, A., Shazeer, N., Parmar, N., et al. (2017). Attention is all you need. arXiv:1706.03762 | VERIFIED | medium | Vaswani, Shazeer, Parmar et al. (2017). Attention Is All You Need. doi:10.48550/arxiv.1706.03762 |  | <https://api.datacite.org/dois/10.48550/arxiv.1706.03762> | 2026-12-25 | UNKNOWN | No change needed. |
| R8 | Incropera, F. P., DeWitt, D. P., Bergman, T. L., &amp; Lavine, A. S. (2007). Fundamentals of heat and mass transfer (6th ed.). Wiley. ISBN 978-0-471-45728-2 | ACCESS_ERROR | low |  |  |  |  | UNKNOWN | Run again when the network is available. |
| R9 | Republik Indonesia. (1997). Undang-Undang Nomor 10 Tahun 1997 tentang Ketenaganukliran. Lembaran Negara Republik Indonesia Tahun 1997 Nomor 23. | UNVERIFIABLE | low |  |  |  |  | UNKNOWN | Check the repository, GARUDA or the issuing body. |
| R10 | Dibyo, S., Hastuti, E. P., &amp; Irianto, I. D. (2016). Analisis desain proses sistem pendingin pada reaktor riset inovatif 50 MW. \*Jurnal Teknologi Reaktor Nuklir Tri Dasa Mega\*, \*17\*(1), 91–99. | METADATA_MISMATCH | high | Dibyo, Hastuti, Irianto. (2015). ANALISIS DESAIN PROSES SISTEM PENDINGIN PADA REAKTOR RISET INOVATIF 50 MW. Jurnal Teknologi Reaktor Nuklir Tri Dasa Mega. 17(1). 19-30. doi:10.17146/tdm.2015.17.1.2235 | year: 2016 → 2015 (one year apart: online-first and print dates may differ); pages: 91–99 → 19-30 | <https://api.crossref.org/works/10.17146/tdm.2015.17.1.2235> | 2026-12-25 | NO_NOTICE_FOUND | Compare with the source and correct. |
| R11 | Parkevich, E. V., Ivanenkov, G. V., Medvedev, M. A., et al. (2018). Mechanisms responsible for the initiation of a fast breakdown in an atmospheric discharge. \*Plasma Sources Science and Technology\*, \*27\*(11), 11LT01. https://doi.org/10.1088/1361-6595/aaebdb | VERIFIED | high | Parkevich, Ivanenkov, Medvedev et al. (2018). Mechanisms responsible for the initiation of a fast breakdown in an atmospheric discharge. Plasma Sources Science and Technology. 27(11). 11LT01. doi:10.1088/1361-6595/aaebdb |  | <https://api.crossref.org/works/10.1088/1361-6595/aaebdb> | 2026-12-25 | CORRECTED | Read the correction. |

## Candidates to check

- **R10** (The work exists (by title, author and year search), but these fields differ: year, pages)
  - ANALISIS DESAIN PROSES SISTEM PENDINGIN PADA REAKTOR RISET INOVATIF 50 MW (2015), <https://doi.org/10.17146/tdm.2015.17.1.2235>
  - OPTIMASI DESAIN TERMOHIDROLIKA TERAS DAN SISTEM PENDINGIN REAKTOR RISET INOVATIF DAYA TINGGI (2015), <https://doi.org/10.17146/tdm.2015.17.3.2327>

## Proposed corrections (not applied)

- **R2** doi:  → 10.17146/tdm.2015.17.3.2321 (<https://api.crossref.org/works/10.17146/tdm.2015.17.3.2321>)
- **R6** doi:  → 10.1126/science.1197258 (<https://api.crossref.org/works/10.1126/science.1197258>)
- **R10** year: 2016 → 2015 (<https://api.crossref.org/works/10.17146/tdm.2015.17.1.2235>)
- **R10** pages: 91–99 → 19-30 (<https://api.crossref.org/works/10.17146/tdm.2015.17.1.2235>)
- **R10** doi:  → 10.17146/tdm.2015.17.1.2235 (<https://api.crossref.org/works/10.17146/tdm.2015.17.1.2235>)

## Claim audit

Claim support was not assessed.

## Limits of this audit

- VERIFIED means that the work exists and the compared metadata agree. The differences column names what could not be checked. It does not rate the work's quality or content.
- NOT_FOUND is not the same as fabricated, and ACCESS_ERROR is not a negative result.
- NO_NOTICE_FOUND does not guarantee that a work has never been retracted.
- OpenAlex and Semantic Scholar re-use Crossref data, so agreement between them is not independent confirmation.
- Sources that could not be reached: arxiv (ID): export.arxiv.org: offline, no stored response; crossref (search): api.crossref.org: offline, no stored response; openalex (search): api.openalex.org: HTTP 429 (recorded); openalex (search): api.openalex.org: offline, no stored response; openlibrary (ISBN): openlibrary.org: offline, no stored response; openlibrary (search): openlibrary.org: offline, no stored response; semanticscholar (search): api.semanticscholar.org: offline, no stored response
