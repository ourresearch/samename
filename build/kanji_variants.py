"""Build samename/data/kanji_variants.tsv: kanji -> other forms of the same character (Unihan kZVariant,
kSemanticVariant, kSpoofingVariant-free; plus kSimplifiedVariant / kTraditionalVariant), for variant kanji in Japanese
names (﨑 / 崎, 髙 / 高, 栁 / 柳) when a name dictionary has only the standard form."""
import collections, os
SRC = os.path.expanduser("~/ox/oxdata/same-name-master-function/sources/unihan/Unihan_Variants.txt")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/kanji_variants.tsv")
v = collections.defaultdict(set)
for line in open(SRC, encoding="utf-8"):
    if line.startswith("#") or not line.strip():
        continue
    cp, field, vals = line.rstrip("\n").split("\t")
    if field not in ("kZVariant", "kSemanticVariant", "kTraditionalVariant", "kSimplifiedVariant"):
        continue
    a = chr(int(cp[2:], 16))
    for x in vals.split():
        b = chr(int(x[2:].split("<")[0], 16))
        if b != a:
            v[a].add(b)
with open(OUT, "w", encoding="utf-8") as f:
    for a in sorted(v):
        f.write(a + "\t" + " ".join(sorted(v[a])) + "\n")
print(len(v), "characters ->", OUT)
