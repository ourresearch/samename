"""Build samename/data/taiwan_syllables.tsv: each Hanyu Pinyin syllable and its Taiwanese / older spellings (Wade-Giles,
Gwoyeu Romatzyh, Tongyong Pinyin, Taiwanese passport surname spellings), for reading a Latin name written in those
systems as pinyin (samename.taiwan; oxjob #2844, gap 3 from #3490). The table is #2579's work/romanization.py (sources:
pypinyin 0.55's Wade-Giles and Gwoyeu Romatzyh converters over every toned syllable; Tongyong's published MOE 2002
rules; passport surname spellings), the same table han_pinyin.csv's 'taiwan' column came from.
  python build/taiwan_syllables.py"""
import csv, os, sys
sys.path.insert(0, os.path.expanduser("~/ox/oxjobs/done/merge-faculty-page-data/work"))
import romanization  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/taiwan_syllables.tsv")
SYSTEMS = ["wade_giles", "gwoyeu", "tongyong", "tw_surname"]
t = romanization.table()
with open(OUT, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    w.writerow(["pinyin"] + SYSTEMS)
    for p in sorted(t):
        w.writerow([p] + [" ".join(sorted(t[p].get(s, ()))) for s in SYSTEMS])
print(len(t), "syllables ->", OUT)
