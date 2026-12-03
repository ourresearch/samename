"""Build samename/data/unihan_japanese.tsv: every kanji's Japanese readings in romaji (Unihan kJapaneseKun and
kJapaneseOn, Unicode License; lowercase, one reading per space)."""
import collections, os, re
SRC = os.path.expanduser("~/ox/oxdata/same-name-master-function/sources/unihan/Unihan_Readings.txt")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/unihan_japanese.tsv")
r = collections.defaultdict(set)
for line in open(SRC, encoding="utf-8"):
    if "\tkJapaneseKun\t" in line or "\tkJapaneseOn\t" in line:
        cp, _, vals = line.rstrip("\n").split("\t")
        for v in vals.split():
            v = re.sub(r"[^a-z]", "", v.lower())
            if v:
                r[chr(int(cp[2:], 16))].add(v)
with open(OUT, "w", encoding="utf-8") as f:
    for ch in sorted(r):
        f.write(ch + "\t" + " ".join(sorted(r[ch])) + "\n")
print(len(r), "kanji ->", OUT)
