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
pip install "samename[all] @ git+https://github.com/rupumped/samename"
```

`[all]` adds the two optional libraries (pykakasi for Japanese readings, Unidecode for other scripts); without them, Latin, Cyrillic, Han, Hangul and Arabic names still work.

Layout:
- `samename/data/`: rule tables (CSV), each row with its source. Built by `build/`, never edited by hand unless the file says so.
- `build/`: scripts that build the tables from public sources (`~/ox/oxdata/same-name-master-function/sources/`).
- `tests/`: fixtures from every judged case in the oxjobs.

Status: under construction. Rules land here one family at a time, each measured on the #2844 gold-pair set before it is used.
Zero LLM calls: LLMs only judge (in the oxjob, not here).

Licence: code MIT (`LICENSE`); data tables keep their sources' licences, some CC BY-SA 4.0 (`NOTICE.md`).
