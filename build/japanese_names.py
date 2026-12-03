"""Build the Japanese name tables (oxjob #2844), from EDRDG's dictionaries (CC BY-SA 4.0, ftp.edrdg.org; retrieved
3 Dec 2026 into ~/ox/oxdata/same-name-master-function/sources/):
  data/jmnedict_names.tsv.gz  kanji spelling -> romaji readings, for JMnedict entries typed surname, place (often a
                              surname), given, masculine, feminine or unclassified (not whole names of famous people)
  data/unihan_japanese.tsv    per-kanji readings: Unihan kJapaneseKun / kJapaneseOn (build/unihan_japanese.py) plus
                              KANJIDIC2's on, kun and nanori (name-only) readings
Kana are romanized with pykakasi (Hepburn).
"""
import collections, gzip, os, re, xml.etree.ElementTree as ET
import pykakasi

S = os.path.expanduser("~/ox/oxdata/same-name-master-function/sources")
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data")
k = pykakasi.kakasi()


@__import__("functools").lru_cache(maxsize=None)
def rom(kana):
    return re.sub(r"[^a-z]", "", "".join(x["hepburn"] for x in k.convert(kana)).lower())


KEEP = {"family or surname", "place name", "female given name or forename", "male given name or forename",
        "given name or forename, gender not specified", "unclassified name"}   # entity texts as the parser expands them
names = collections.defaultdict(set)
n = 0
for ev, el in ET.iterparse(gzip.open(f"{S}/JMnedict.xml.gz"), events=("end",)):
    if el.tag != "entry":
        continue
    types = {t.text or "" for t in el.iter("name_type")}
    if types & KEEP:
        kebs = [x.text for x in el.iter("keb")]
        rebs = [x.text for x in el.iter("reb")]
        for kb in kebs:
            if kb and 1 <= len(kb) <= 4 and re.fullmatch(r"[㐀-鿿々]+", kb):
                for rb in rebs:
                    r = rom(rb)
                    if r:
                        names[kb].add(r)
        n += 1
    el.clear()
with gzip.open(f"{D}/jmnedict_names.tsv.gz", "wt", encoding="utf-8") as f:
    for kb in sorted(names):
        f.write(kb + "\t" + " ".join(sorted(names[kb])) + "\n")
print(n, "entries kept;", len(names), "kanji spellings ->", f"{D}/jmnedict_names.tsv.gz")

per = collections.defaultdict(set)
for line in open(f"{D}/unihan_japanese.tsv", encoding="utf-8"):
    ch, rs = line.rstrip("\n").split("\t")
    per[ch] |= set(rs.split())
added = 0
for ev, el in ET.iterparse(gzip.open(f"{S}/kanjidic2.xml.gz"), events=("end",)):
    if el.tag != "character":
        continue
    lit = el.findtext("literal")
    for r in list(el.iter("reading")) + list(el.iter("nanori")):
        if r.tag == "reading" and r.get("r_type") not in ("ja_on", "ja_kun"):
            continue
        t = re.sub(r"[.\-].*$", "", r.text or "")          # okurigana after '.' dropped: たか.い -> たか
        x = rom(t)
        if x and x not in per[lit]:
            per[lit].add(x); added += 1
    el.clear()
with open(f"{D}/unihan_japanese.tsv", "w", encoding="utf-8") as f:
    for ch in sorted(per):
        f.write(ch + "\t" + " ".join(sorted(per[ch])) + "\n")
print(added, "readings added from KANJIDIC2;", len(per), "kanji")
