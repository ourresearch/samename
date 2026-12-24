"""Build the three tables that tell which part of a spaced Han name is the surname (oxjob #3973):
  data/chinese_surname_chars.tsv   character, times it is a surname, times it is in a given name. From (a) the surname-first
      names of Chinese-language faculty lists (#2844 gold/FAC_han.tsv) and (b) the ORCID records of #3973's dev half
      (orcid_order.parquet; the held-out half is never read), one count per person. Counts only, no names.
  data/jmnedict_kinds.tsv.gz       kanji spelling -> s (surname), g (given name), sg (both), from JMnedict's name types
      (EDRDG, CC BY-SA 4.0). Only spellings typed surname / given / masc / fem."""
import collections, csv, gzip, os, re, xml.etree.ElementTree as ET
import pandas as pd
O = os.path.expanduser("~/ox/oxdata/")
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/")
COMPOUND = {l for l in "欧阳 歐陽 司马 司馬 上官 诸葛 諸葛 夏侯 东方 東方 皇甫 尉迟 尉遲 公孙 公孫 慕容 令狐 司徒 端木 长孙 長孫 宇文 南宫 南宮".split()}
s, g = collections.Counter(), collections.Counter()
seen = set()
for r in csv.DictReader(open(O + "same-name-master-function/gold/FAC_han.tsv", encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
    n = re.sub(r"[\s　]", "", r["researcher_name"])
    if (r["uni"], n) in seen or not re.fullmatch("[㐀-鿿]{2,4}", n) or r["cc"] not in ("CN", "TW", "HK", "MO"):
        continue
    seen.add((r["uni"], n)); k = 2 if n[:2] in COMPOUND else 1
    if k == 1:
        s[n[0]] += 1
    g.update(n[k:])
a = sum(s.values())
x = pd.read_parquet(O + "samename-japanese-given-name-first/orcid_order.parquet")
x = x[(x.half == "dev") & x.grp.isin(["zh", "other", "ko_hanja"])].drop_duplicates("orcid")
for su, gi in zip(x.sur, x.given):
    if len(su) == 1:
        s[su] += 1
    g.update(gi)
print("people", a, "+", len(x), "; surnames", len(s))
with open(D + "chinese_surname_chars.tsv", "w", encoding="utf-8") as f:
    for c in sorted(set(s) | set(g), key=lambda c: (-s[c], -g[c], c)):
        f.write(f"{c}\t{s[c]}\t{g[c]}\n")
KIND = {"family or surname": "s", "female given name or forename": "g", "male given name or forename": "g",
        "given name or forename, gender not specified": "g"}
kinds = collections.defaultdict(set); texts = collections.Counter()
for ev, el in ET.iterparse(gzip.open(O + "same-name-master-function/sources/JMnedict.xml.gz"), events=("end",)):
    if el.tag == "entry":
        t = {x.text or "" for x in el.iter("name_type")}; texts.update(t)
        for kb in (x.text for x in el.iter("keb")):
            if kb and 1 <= len(kb) <= 4 and re.fullmatch("[㐀-鿿々]+", kb):
                kinds[kb] |= {KIND[y] for y in t if y in KIND}
        el.clear()
assert all(texts[k] for k in KIND), texts
with gzip.GzipFile(D + "jmnedict_kinds.tsv.gz", "wb", mtime=0) as f:
    f.write("".join(f"{k}\t{'sg' if len(v) == 2 else next(iter(v))}\n" for k, v in sorted(kinds.items()) if v).encode())
print(collections.Counter("".join(sorted(v)) for v in kinds.values()))

# surname misreadings. A surname character keeps (1) its main reading in pypinyin (single reading) and (2) every reading some
# bearer uses; the pinyin and Taiwanese spellings of its other readings are misreadings, unless a kept reading or a bearer
# gives the same spelling. Simplified and traditional forms of one surname share their evidence (叶 / 葉).
import sys
from pypinyin import Style, pinyin  # noqa: E402
sys.path.insert(0, os.path.join(D, "../.."))
from samename import han  # noqa: E402
from samename.text import fold  # noqa: E402
HALF = sys.argv[1] if len(sys.argv) > 1 else "dev"
OUT = sys.argv[2] if len(sys.argv) > 2 else D + "chinese_surname_misreadings.tsv"
tw = {r["pinyin"]: {w for k in ("wade_giles", "gwoyeu", "tongyong", "tw_surname") for w in (r[k] or "").split()}
      for r in csv.DictReader(open(D + "taiwan_syllables.tsv", encoding="utf-8"), delimiter="\t")}
var = collections.defaultdict(set)
for ln in open(D + "kanji_variants.tsv", encoding="utf-8"):
    p, qs = ln.rstrip("\n").split("\t")
    for q in qs.split():
        var[p].add(q); var[q].add(p)


def forms(r):
    return {r, r.replace("v", "u"), r.replace("v", "yu")} | tw.get(r, set()) | tw.get(r.replace("v", "u") if "v" not in r else r, set())


x = pd.read_parquet(O + "samename-japanese-given-name-first/orcid_order.parquet")
x = x[(x.half == HALF) & (x.kind == "same_full") & x.grp.isin(["zh", "other"]) & (x.sur.str.len() == 1)]
use = collections.defaultdict(collections.Counter)
for su, l in zip(x.sur, x.latin):
    use[su][fold(l.split()[-1])] += 1
n = 0
with open(OUT, "w", encoding="utf-8") as f:
    for su in sorted(use):
        seen = sum((use[c] for c in {su} | var[su] if c in use), collections.Counter())
        if sum(seen.values()) < 10:
            continue
        sp = han.spellings(su, "pinyin")
        reads = {r for r in sp if r in tw or "v" in r}
        main = {pinyin(c, style=Style.NORMAL)[0][0].replace("ü", "v") for c in {su} | var[su] if c in use}
        kept = {r for r in reads if r in main or seen[r]} | main
        ok = set(seen).union(*(forms(r) for r in kept))
        bad = sorted((sp | han.spellings(su, "taiwan")) - ok)
        if bad:
            n += len(bad); f.write(su + "\t" + " ".join(bad) + "\n")
print("misreadings:", n)
