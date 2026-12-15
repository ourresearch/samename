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

## compare_journal: printed journal names (oxjob #3511)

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
