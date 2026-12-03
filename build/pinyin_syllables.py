"""Build samename/data/pinyin_syllables.txt: every toneless Hanyu Pinyin syllable (ü written v), from pypinyin's
character table (pypinyin 0.55, MIT). Used by the pinyin guard: two different valid pinyin name parts are different
names (Xu / Hu, Bin / Bing), so no spelling rule may join them (#2597 rule PY0).
Syllables fewer than 6 characters carry are dropped (wong, seng, eng, bong, lo, o, ei, kei, gei, shei ...): mostly
interjections and colloquial readings that never spell a Mandarin name, while wong / seng / eng / bong are common
Cantonese and Hokkien name spellings (#2844 EXPLORE § 7). #2597's live guard keeps them; a difference to note at parity.
"""
import collections
import os
import unicodedata
from pypinyin.pinyin_dict import pinyin_dict

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/pinyin_syllables.txt")
count = collections.Counter()
for v in pinyin_dict.values():
    seen = set()
    for r in v.split(","):
        s = unicodedata.normalize("NFD", r).replace("ü", "v")
        s = "".join(c for c in s if not unicodedata.combining(c)).lower()
        if s.isalpha() and any(ch in s for ch in "aeiouv") and s not in ("m", "n", "ng", "hm", "hng"):
            seen.add(s)
    count.update(seen)
syl = {s for s, n in count.items() if n >= 6}
with open(OUT, "w") as f:
    f.write("\n".join(sorted(syl)) + "\n")
print(len(syl), "syllables ->", OUT)
