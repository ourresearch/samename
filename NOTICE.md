# Data sources and licences

samename's rule tables in `samename/data/` are built from the sources below by the scripts in `build/`. Each table keeps the licence of the source it is derived from; where a table mixes sources, every licence listed for it applies.

| Table(s) | Source | Licence |
|---|---|---|
| `jmnedict_names.tsv.gz`, `jmnedict_kinds.tsv.gz`, part of `unihan_japanese.tsv` | JMnedict and KANJIDIC2, Electronic Dictionary Research and Development Group (EDRDG), https://www.edrdg.org/ | CC BY-SA 4.0 (EDRDG licence, https://www.edrdg.org/edrdg/licence.html) |
| `greek_romanizations.tsv` | English Wikipedia, "Romanization of Greek" (rev. 1360821942, retrieved 15 Dec 2026): its tables of BGN/PCGN 1962, ELOT 743 (types 1 and 2), UN 1987, ISO 843:1997, ALA-LC 2010 and the traditional Latinized spellings, applied to Greek given names from Wikidata (given-name items with a Greek-script native label or Greek label, CC0) | CC BY-SA 4.0 (Wikipedia tables); names CC0 |
| `palladius.tsv` | Russian Wikipedia, "Транскрипционная система Палладия" (Palladius system syllable table), retrieved 4 Dec 2026 | CC BY-SA 4.0 |
| `han_hokkien.csv` | ChhoeTaigi database (https://github.com/ChhoeTaigi/ChhoeTaigiDatabase): iTaigi Chinese-Taiwanese dictionary (CC0) and the Taiwan-Chinese online dictionary (CC BY-SA 4.0) | CC BY-SA 4.0 |
| `han_cantonese.csv`, `han_pinyin.csv`, `korean_hanja.tsv`, `korean_spellings.tsv`, `kanji_variants.tsv`, part of `unihan_japanese.tsv` | Unicode Han Database (Unihan), https://www.unicode.org/charts/unihan.html | Unicode License v3 (https://www.unicode.org/license.txt) |
| `han_pinyin.csv`, `pinyin_syllables*.txt` | pypinyin (https://github.com/mozillazg/python-pinyin) readings | MIT |
| `catalan_given_names.csv`, `catalan_candidates.csv`, `ukru_wikidata_patr_bases.json`, part of `given_name_variants.csv` and `given_variants_public.tsv` | Wikidata (https://www.wikidata.org/) | CC0 1.0 |
| `catalan_given_names.csv`, `catalan_candidates.csv` | Idescat, "Names of the population, Catalonia" (https://www.idescat.cat/) | Idescat open data terms (reuse with attribution) |
| part of `given_name_variants.csv` and `given_variants_public.tsv` | carltonnorthern/nicknames (https://github.com/carltonnorthern/nicknames) | Apache-2.0 |
| part of `given_variants_public.tsv` | JRC-Names, European Commission Joint Research Centre (https://data.jrc.ec.europa.eu/) | CC BY 4.0 |
| part of `given_variants_public.tsv`, `han_attested*.csv`, `level_lr*.csv` | ORCID public data (names people state on their own records) | CC0 1.0 |
| `aff_ror_names.tsv.gz`, `aff_places.tsv` (via ROR locations) | Research Organization Registry (ROR), https://ror.org/ | CC0 1.0 |
| `aff_places.tsv` (city, region and country names in ROR's locations) | GeoNames (https://www.geonames.org/), as carried in ROR records | CC BY 4.0 |
| `aff_institutions.tsv.gz`, `aff_level_lr.csv` | OpenAlex institutions and Opus-judged OpenAlex affiliation pairs (oxjob #3107) | CC0 1.0 |
| `journal_abbr.tsv`, `journal_abbr_tokens.txt` (journal-title word abbreviations) | NLM Catalog (US National Library of Medicine): journal titles with their ISO 4 abbreviations, via OpenAlex's `nlm_catalog` copy (oxjob #3511) | US Government work, public domain |
| `journal_words.tsv` (words of journal names) | OpenAlex sources (oxjob #3511) | CC0 1.0 |
| `given_compounds.tsv` | Wikidata (https://www.wikidata.org/): given-name items with "has part(s)" (P527) and its series ordinal (P1545), retrieved 16 Dec 2026 (oxjob #3501) | CC0 1.0 |
| `given_short_forms.tsv` | English Wiktionary (https://en.wiktionary.org/), given-name entries in 33 languages, via kaikki.org's wiktextract extracts (https://kaikki.org/), retrieved 15 Dec 2026 (oxjob #3501) | CC BY-SA 4.0 |
| `name_token_freq.tsv.gz`, `level_lr*.csv`, `translit_swaps.csv`, `ukru_*`, `ukru_latin_given.tsv`, counts in other tables | OpenAlex (https://openalex.org) | CC0 1.0 |

Korean surname spellings also follow Wikipedia's "List of Korean surnames" (CC BY-SA 4.0); the Đ = dj / gj rule follows Wikipedia's "Gaj's Latin alphabet" (CC BY-SA 4.0); Hong Kong spellings follow Wikipedia's "Hong Kong Government Cantonese Romanisation".

## Optional libraries

`pykakasi` (Japanese readings) and `Unidecode` (other scripts) are GPL-licensed. samename does not include them; they are optional extras (`pip install samename[all]`) imported only when a name needs them.
