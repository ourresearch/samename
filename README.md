# samename

One function that says whether two printed personal names are renderings of the same name, using what OpenAlex has learned about name variation (oxjob #2844).

```python
from samename import compare
r = compare("Khilola Alimova", "Alimova, Xilola", hints={"country": "UZ"})
r.level    # 'VARIANT'
r.lr       # likelihood ratio: P(level | one person) / P(level | two people with near names), measured on OpenAlex
r.reasons  # which rules fired, e.g. ['TK01 x/kh (Uzbek Latin)']
```

Scope (Nick, 3 Dec 2026): **same name, not same person.** "Wei Zhang" / "Wei Zhang" is EXACT but weak evidence of one person; how many people share a name is returned separately (`rarity()`), and callers (MatchAuthors, AER models #2818 / #2819, faculty merge #2579) combine the two.

Levels, strongest first: EXACT, FOLD_EQUAL, VARIANT, TYPO, COMPATIBLE, SURNAME_ONLY, CONFLICT, DIFFERENT.

Generation marks (oxjob #3593; Nick, 16 Dec 2026: "Jr./Sr. should be different names") are read into their own field, not deleted: two marks that differ are **DIFFERENT** ('N. Giordano Jr.' / 'N. Giordano Sr.', 'John Smith II' / 'III', 'Silva Filho' / 'Silva Neto'); a mark on one side only is at most **COMPATIBLE**, reason 'one name carries a generation mark the other lacks' ('Iztok Fister Jr.' / 'Iztok Fister': one person drops the mark often, 644 pairs under one ORCID iD; a father and son on one byline are the caller's to split); the same mark spelled two ways is FOLD_EQUAL (Jr. / Junior / Júnior / Jnr, Sr. / Senior / Snr, II / 2nd, III / 3rd, fils / père; Filho, Neto, Sobrinho each its own mark). Only a word in a final position with two other name words beside it counts, so 'Hansen, JR' (initials) and 'Mineharu Ii' (a Japanese surname) are not marks. Switch: `FEATURES["generation_marks"]`; rules: `samename/generation.py`.

Names printed given name first (oxjob #3973, switches `japanese_given_first` and `han_given_first`): a kanji, kana, Chinese or Korean name printed as two parts with a space is also read with the parts turned round, when the parts look that way: '徹 田中' / 'T. Tanaka', '伟 王' / 'W. Wang' and '민수 김' / 'M. Kim' are COMPATIBLE like the surname-first forms, and a wrong initial ('義章 加藤' / 'K. Kato') is CONFLICT. Which part is the surname comes from JMnedict's name types (Japanese) and from how often a character is a surname on faculty lists and ORCID records (Chinese). A name that can be read both ways keeps its printed order. On 9,481 held-out ORCID people, given name first against their own initials: 56 -> 22,672 of 23,232 accepted (surname first: 23,150).

Chinese surname readings (oxjob #3973, switch `surname_misreadings`): a common surname is not read by another reading of its character: 王 is Wang, not Yu ('王 晓先' / 'X. Yu' is DIFFERENT). The main dictionary reading and every reading a bearer uses on ORCID are kept, and Cantonese, Hokkien and Korean spellings are not touched (`data/chinese_surname_misreadings.tsv`, `build/given_first_tables.py`).

Names printed twice (oxjob #4556, 0.3.1): one word once and twice ('Enizar' / 'Enizar Enizar', in any script) is COMPATIBLE, because 'Li Li' can be a surname and a given name; a full Chinese, Japanese or Korean name printed twice ('王伟' / '王伟 王伟', switch `doubled_cjk`) is FOLD_EQUAL.

Two more outputs, set on pairs samename rejects (CONFLICT or DIFFERENT), to find people whose surname changed (marriage, divorce, a kept maiden name), read from the two printed names alone (oxjob #3503). They are attributes, not tuple fields: `level, reasons = compare(a, b)` and `==` work as before, and they never change the level.

```python
r = compare("Marcela Ševčíková", "Marcela Janošková")
r.level, r.given_names_match                         # 'DIFFERENT', True: surname replaced
r = compare("Jessica G. Briggs", "Jessica Briggs Baffoe-Djan")
r.level, r.surname_in_other_and_given_names_match    # 'CONFLICT', True: surname kept beside a new one
r.notes                                              # which words fired
```

How strong they are, measured on OpenAlex name pairs (one person: two names printed with one ORCID iD, 314,003 pairs; two people: a name from another iD in the same country, 301,955 pairs). Likelihood ratio (LR) = share of one-person pairs with the flag / share of two-people pairs with it:

| flag | LR |
|---|---|
| surname_in_other_and_given_names_match | ~140 (439 vs 3 pairs) |
| given_names_match, given name used by < 1,000 printed names (`rarity()`) | ~30 |
| 1,000-9,999 | ~9 |
| 10,000-99,999 | ~2.7 |
| 100,000 or more (Wei, Maria, Ahmed ...) | ~1.3 (no evidence) |

Two people on one byline share a common given name more often than one person's names do (LR 0.4 for given names used by 100,000+ names), so read `given_names_match` with `rarity()`. Names printed family name first (Han Xin-ming, Nguyen Thanh Phuong) are skipped. Full tables: oxjob #3503 EXPLORE.md.

Two more outputs on every pair (oxjob #3972, 0.3.0): `r.agreed` says what agreed on an accepted pair, ('FULL' | 'INITIALS' | 'SURNAME', same words, initials), and `r.near` why a rejected pair is still worth a look: 'typo', 'middle', 'extra', 'pinyin', 'surname' or 'han' (None = two names). They don't change `level`.

## samename.block: billions of pairs (oxjob #3972)

`compare()` takes about 1 ms a pair. `samename.block` is the same rules compiled (needs gcc), for filtering before any model: 0.7 microseconds a pair on one thread, after ~50 microseconds a name and ~55 a candidate word pair once.

```python
from samename.block import Names, CLASSES
nm = Names(list_of_distinct_names)
out = nm.pairs(i, j)          # uint8 [n, 8]; CLASSES[out[k, 0]] is the class
```

Classes, strongest first: FULL, INI2, INI1, INI1P, SUR (the surname and a full given name / 2+ initials / the same single initial / an initial against more / no given name), then the near misses typo, middle, extra, pinyin, surname, and none. It is a filter, not `compare()`: it accepts a little more, and parity is measured, not guaranteed. On all same-surname pairs of OpenAlex it leaves 13T of 115T, and on held-out judged researchers it loses 0.6% of a person's true pairs, mostly wrong labels.

## Install

Install (Python 3.11+):

```bash
pip install "samename[all] @ git+https://github.com/ourresearch/samename"
```

`[all]` adds the two optional libraries (pykakasi for Japanese readings, Unidecode for other scripts); without them, Latin, Cyrillic, Han, Hangul and Arabic names still work.

In Databricks SQL (Unity Catalog Python function; `sql/samename_compare.sql`, registered by `build/databricks_udf.py`):

```sql
SELECT openalex.oxjobs.samename_compare('Đurđević-Milošević, Dragica', 'Dragica Djurdjevic-Milosevic')
-- {"level": "FOLD_EQUAL", "accepted": true, "reasons": ["case, accents, punctuation or order (đ written dj / gj)"]}
```

Same answers as the Python package (all 17,197 pairs of the #2844 ORCID gold set). Python functions are much slower than SQL, and a query may call them at most 5 times: put the distinct name pairs in a table, call the function once in a `CREATE TABLE ... AS SELECT` over it, and join the result back.

## compare_aff: printed affiliations (oxjob #3107)

The second master function: are two printed (raw) affiliation strings the same affiliation?

```python
from samename import compare_aff
r = compare_aff("Dept. of Physics, Univ. of Vienna, Austria", "Department of Physics, University of Vienna")
r.level    # 'EXACT'
r.lr       # 136: P(level | same affiliation) / P(level | not), on Opus-judged pairs one ORCID iD printed
r.reasons  # ['address added, dropped or changed']
```

Scope (Nick, 9 Dec 2026): **EXACT = the same affiliation**, the same place however it is printed: punctuation, case, abbreviations (Univ., Dept.), word order, an added or dropped street / city / postcode / country / e-mail, an acronym, an intermediate level (`Division of Rheumatology, [Department of Internal Medicine,] Faculty of Medicine, Uludag University`), a one-letter slip. A city that is part of an organisation's ROR name (`University of California, Los Angeles`) is name, not address; two strings naming different cities or countries, or a different number of affiliations (`;`), are never EXACT.

Status: rule families 1 (rendering) and 2 (institutions). The strings are the only input (Nick, 9 Dec: no hints; the aim is to replace the affiliation matcher one day, so its institution ids are a baseline, not an input). Levels: `EXACT` (same affiliation however printed), `NESTED` (one string is inside the other: a department and its university), `SAME_INSTITUTION` (other unit or campus of one institution), `RELATED` (different institutions under one parent, e.g. two Chinese Academy of Sciences institutes), `DIFFERENT` (look-alike names in another place included), `NO_ORG` (a string names no organisation). Institution knowledge comes from the bundled ROR / OpenAlex tables. Measured on Opus draws (#3107 EXPLORE): EXACT is judged the same affiliation on 199 of 200 fresh held-out EXACT calls, and catches 128 of 217 same-affiliation pairs one ORCID iD printed (uniform draws). Likelihood ratios: `samename/data/aff_level_lr.csv` (`build/calibrate_aff.py`). Tables: `aff_places.tsv` (`build/aff_places.py`), `aff_ror_names.tsv.gz` and `aff_institutions.tsv.gz` (`build/aff_ror.py`). ~0.8 ms a pair after a ~7 s first call (loading the ROR name index).

## compare_journal: printed journal names (oxjob #3511) — deprecated

**Deprecated (Nick, 16 Dec 2026).** Built as a journal feature for AER seat matching, but there the two works' source ids answer the question: on 7,339 same-ORCID and 27,472 namesake seat pairs, 96.5% had a source id on both works (same id: 14.1% of same-author pairs vs 3.0% of namesakes), and comparing names added a same-journal call beyond the ids on 4 same-author pairs, 1 of them right. AER uses `source` (SOURCE_IDS_MATCH / SOURCE_IDS_MISSING / ONLY_ONE_SOURCE_ID / SOURCE_IDS_DONT_MATCH, oxjob #3216 FEATURES.md #17) instead. The function still works and its tests still run (calling it warns once, `DeprecationWarning`); no further rule rounds or LR fit. Last measured (held out, Opus 5.5 judge): EXACT 84/84 precise, 88.4% recall on uniform printed names; known flaw: a one-letter slip on a one-word name is EXACT (`Materials` / `Materiais`). Results: #3511 EXPLORE § 3-11.

The third master function: are two printed journal (source) names the same journal name?

```python
from samename import compare_journal
r = compare_journal("J. Am. Chem. Soc.", "Journal of the American Chemical Society")
r.level    # 'EXACT'
r.lr       # None until fitted on judged pairs (#3511 ACCEPTANCE Test 2)
r.reasons  # ['abbreviations']
```

Scope (proposed 15 Dec 2026, waits for Nick's yes): **EXACT = the same title, however printed**: case, accents, punctuation and spacing (walden's letters-and-digits key), `&` / `and`, a leading `The`, ISO 4 / NLM abbreviations, words run together, a medium, place or start-year qualifier (`(Print)`, `(Basel)`) or an acronym on one side, volume / issue / pages tails, a conference's year and ordinal. Same name, not same journal: two journals that share a name are EXACT here, as two people who share a name are for `compare()`. Levels: `EXACT`, `SUBTITLE` (one adds a subtitle), `RELATED` (one title family, another section or series: Physical Review A / B), `DIFFERENT` (other place or start year included; names in two scripts until the registry family is built), `NO_NAME` (an ISSN, DOI, URL or generic word). Strings only. Tables: `journal_abbr.tsv`, `journal_abbr_tokens.txt` (NLM title / ISO 4 pairs) and `journal_words.tsv` (OpenAlex source names), built by `build/journal_tables.py`; places from `aff_places.tsv`. ~0.2 ms a pair.

Layout:
- `samename/data/`: rule tables (CSV), each row with its source. Built by `build/`, never edited by hand unless the file says so.
- `build/`: scripts that build the tables from public sources (`~/ox/oxdata/same-name-master-function/sources/`).
- `tests/`: fixtures from every judged case in the oxjobs.

Status: under construction. Rules land here one family at a time, each measured on the #2844 gold-pair set before it is used.
Zero LLM calls: LLMs only judge (in the oxjob, not here).

Licence: code MIT (`LICENSE`); data tables keep their sources' licences, some CC BY-SA 4.0 (`NOTICE.md`).
