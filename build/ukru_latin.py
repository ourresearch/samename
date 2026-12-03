"""Build samename/data/ukru_latin_given.tsv: Ukrainian / Russian forms of one given name in Latin letters
(Oleksandra / Alexandra, Mykola / Nikolay, Iryna / Irina), from #2186's checked Cyrillic table
(samename/data/ukru_table_checked.json: accepted pairs, i.e. Wikidata-confirmed or fold-equal). Each Cyrillic form is
romanized in Ukraine's national system (2010) and BGN/PCGN, then keyed with #2597's Cyrillic romanization family, so
any common Latin spelling of either form meets the pair. Output: key_a, key_b, uk, ru."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from samename import swaps, ukru

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/ukru_latin_given.tsv")
t = ukru.load_table()
pairs = set()
for (uk, ru), status in t["given"].items():
    if status not in ("fold", "wikidata", "built"):
        continue
    ku = {swaps.family_key(ukru.romanize(uk, s), "cyrillic") for s in ("ua2010", "bgn")}
    kr = {swaps.family_key(ukru.romanize(ru, "bgn"), "cyrillic")}
    for a in ku:
        for b in kr:
            if a != b:
                pairs.add((min(a, b), max(a, b), uk, ru))
with open(OUT, "w", encoding="utf-8") as f:
    for p in sorted(pairs):
        f.write("\t".join(p) + "\n")
print(len(pairs), "Latin key pairs ->", OUT)
