"""Build samename/data/han_pinyin.csv: every Han character's pinyin readings and their Taiwanese spellings.
Readings (any reading counts, Nick 3 Dec 2026): pypinyin 0.55 heteronyms plus every Mandarin reading in Unicode Unihan
(kHanyuPinyin, kMandarin, kXHC1983, kTGHZ2013); ü as v / u / yu. Taiwanese spellings from #2579 work/romanization.py
(Wade-Giles, Gwoyeu Romatzyh, Tongyong, passport surnames)."""
import csv, os, sys, unicodedata
from pypinyin import Style, pinyin
from pypinyin.pinyin_dict import pinyin_dict
sys.path.insert(0, os.path.expanduser("~/ox/oxjobs/working/merge-faculty-page-data/work"))
import romanization  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/han_pinyin.csv")
tw = romanization.table()
import collections, re
UNI = collections.defaultdict(set)
for line in open(os.path.expanduser("~/ox/oxdata/same-name-master-function/sources/unihan/Unihan_Readings.txt"), encoding="utf-8"):
    m = re.match(r"^U\+([0-9A-F]+)\t(kHanyuPinyin|kMandarin|kXHC1983|kTGHZ2013)\t(.*)$", line.rstrip("\n"))
    if not m:
        continue
    for v in re.split(r"[ ,]", m.group(3)):
        v = v.split(":")[-1]
        t = unicodedata.normalize("NFD", v).replace("u\u0308", "v")
        t = "".join(c for c in t if not unicodedata.combining(c)).lower()
        if t.isalpha():
            UNI[chr(int(m.group(1), 16))].add(t)
with open(OUT, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f); w.writerow(["char", "spellings", "taiwan"])
    for cp in sorted(set(pinyin_dict) | {ord(c) for c in UNI}):
        ch = chr(cp)
        reads = {r.replace("ü", "v") for r in pinyin(ch, style=Style.NORMAL, heteronym=True)[0] if r.isalpha()} | UNI.get(ch, set())
        sp = {x for r in reads for x in (r, r.replace("v", "u"), r.replace("v", "yu"))}
        t = {x for r in reads for sps in tw.get(r, {}).values() for x in sps}
        if sp:
            w.writerow([ch, " ".join(sorted(sp)), " ".join(sorted(t))])
print("->", OUT)
