"""Build samename/data/palladius.tsv: Hanyu Pinyin syllable -> Palladius Cyrillic spelling (the Palladius system, the
standard Russian Cyrillization of Mandarin since the 19th century). Source: Russian Wikipedia, "Транскрипционная
система Палладия" (CC BY-SA 4.0), syllable table, raw wikitext retrieved 4 Dec 2026 into
~/ox/oxdata/same-name-master-function/sources/palladius_ruwiki.wikitext. Pairs are written "ji — цзи" in its rows."""
import os, re
SRC = os.path.expanduser("~/ox/oxdata/same-name-master-function/sources/palladius_ruwiki.wikitext")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/palladius.tsv")
text = open(SRC, encoding="utf-8").read()
pairs = set()
for py, cy in re.findall(r"(?<![a-zü])([a-zü]{1,6})\s+—\s+([а-яё]{1,6})(?![а-яё])", text):
    pairs.add((py.replace("ü", "v"), cy))
with open(OUT, "w", encoding="utf-8") as f:
    for py, cy in sorted(pairs):
        f.write(f"{py}\t{cy}\n")
print(len(pairs), "syllable pairs ->", OUT)
