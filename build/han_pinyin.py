"""Build samename/data/han_pinyin.csv: every Han character's pinyin readings (pypinyin 0.55 heteronyms, ü as v / u / yu)
and their Taiwanese spellings (#2579 work/romanization.py: Wade-Giles, Gwoyeu Romatzyh, Tongyong, passport surnames)."""
import csv, os, sys, unicodedata
from pypinyin import Style, pinyin
from pypinyin.pinyin_dict import pinyin_dict
sys.path.insert(0, os.path.expanduser("~/ox/oxjobs/working/merge-faculty-page-data/work"))
import romanization  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/han_pinyin.csv")
tw = romanization.table()
with open(OUT, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f); w.writerow(["char", "spellings", "taiwan"])
    for cp in sorted(pinyin_dict):
        ch = chr(cp)
        reads = {r.replace("ü", "v") for r in pinyin(ch, style=Style.NORMAL, heteronym=True)[0]}
        sp = {x for r in reads for x in (r, r.replace("v", "u"), r.replace("v", "yu"))}
        t = {x for r in reads for sps in tw.get(r, {}).values() for x in sps}
        if sp:
            w.writerow([ch, " ".join(sorted(sp)), " ".join(sorted(t))])
print("->", OUT)
