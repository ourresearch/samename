"""Compound given names and their parts, from Wikidata (oxjob #3501): data/given_compounds.tsv.

Source: Wikidata (CC0). Given-name items (P31 = male given name Q12308941, female given name Q11879590, unisex given
name Q3409032, given name Q202444) with a "has part(s)" (P527) statement naming another item, and the statement's
"series ordinal" (P1545) when present: Jong-hwa = Jong (1) + Hwa (2), Annemarie = Anne + Marie, Claire-Sophie =
Claire (1) + Sophie (3; 2 is the hyphen). English or multilingual labels. Queries (Wikidata Query Service, 16 Dec 2026):
  SELECT ?item ?part ?ord WHERE { ?item wdt:P31 wd:<class> . ?item p:P527 ?st . ?st ps:P527 ?part .
                                  OPTIONAL { ?st pq:P1545 ?ord } }                       -> hp_<class>.tsv
  SELECT ?item ?label WHERE { ?item wdt:P31 wd:<class> . ?item rdfs:label ?label .
                              FILTER(LANG(?label) IN ('en','mul')) }                     -> given_<class>.tsv
kept in ~/ox/oxdata/samename-short-forms/sources/wikidata/ (retrieved.txt).
Rows: compound (folded, parts glued: jonghwa), first (its first part: jong), rest (the compound after the first part:
hwa), item (Wikidata id). The first part is the part with the lowest ordinal, else the part whose label starts the
compound's label. Rows whose compound does not begin with the first part's folded form are dropped (Joong-eun has the
part Jung: a spelling, not a prefix).
  python build/wikidata_compound_given.py
"""
import collections, csv, glob, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from samename import swaps     # noqa: E402

SRC = os.path.expanduser("~/ox/oxdata/samename-short-forms/sources/wikidata")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/given_compounds.tsv")
LATIN = re.compile(r"^[A-Za-zÀ-ɏḀ-ỿ'’ -]+$")


def qid(s):
    return s.strip().strip("<>").rsplit("/", 1)[-1]


def fold(label):
    return "".join(swaps.fold_ext(p) for p in re.split(r"[\s\-‐'’]+", label) if p)


labels = collections.defaultdict(set)
for fn in glob.glob(f"{SRC}/given_*.tsv"):
    for line in open(fn, encoding="utf-8"):
        if line.startswith("?"):
            continue
        f = line.rstrip("\n").split("\t")
        if len(f) < 2:
            continue
        it, lab = f[:2]
        lab = re.sub(r'^"|"@[a-z-]+$', "", lab)
        if LATIN.match(lab):
            labels[qid(it)].add(lab)
parts = collections.defaultdict(list)
for fn in glob.glob(f"{SRC}/hp_*.tsv"):
    for line in open(fn, encoding="utf-8"):
        if line.startswith("?"):
            continue
        f = line.rstrip("\n").split("\t")
        if len(f) < 2:
            continue
        it, pt = qid(f[0]), qid(f[1])
        ordv = f[2].strip('"').split('"')[0] if len(f) > 2 and f[2] else ""
        parts[it].append((int(ordv) if ordv.isdigit() else 99, pt))
rows = set()
for it, ps in parts.items():
    for lab in labels.get(it, ()):
        c = fold(lab)
        ps_sorted = sorted(ps)
        firsts = [p for o, p in ps_sorted if o == ps_sorted[0][0]] if ps_sorted[0][0] != 99 else [p for o, p in ps_sorted]
        for p in firsts:
            for pl in labels.get(p, ()):
                f1 = fold(pl)
                if len(f1) >= 2 and c.startswith(f1) and len(c) - len(f1) >= 2:
                    rows.add((c, f1, c[len(f1):], it))
with open(OUT, "w", encoding="utf-8") as f:
    f.write("compound\tfirst\trest\titem\n")
    for r in sorted(rows):
        f.write("\t".join(r) + "\n")
print(len(parts), "items with parts;", len(rows), "rows ->", OUT)
