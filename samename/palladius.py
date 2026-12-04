"""Chinese names written in Cyrillic by the Palladius system (Ма Цзиньюй = Ma Jinyu), oxjob #2844 EXPLORE § 22.

data/palladius.tsv: pinyin syllable -> Palladius spelling, from Russian Wikipedia's "Транскрипционная система
Палладия" (CC BY-SA 4.0; build/palladius.py). A Cyrillic word is read back as pinyin by segmenting it into Palladius
syllables (a hard sign ъ may separate them: Синъань); every segmentation is kept.
"""
import csv
import functools
import itertools
import os
import re

from .text import DATA


@functools.lru_cache(maxsize=1)
def _table():
    rev = {}
    for py, cy in csv.reader(open(os.path.join(DATA, "palladius.tsv"), encoding="utf-8"), delimiter="\t"):
        rev.setdefault(cy, set()).add(py)
    return rev


@functools.lru_cache(maxsize=100000)
def to_pinyin(word):
    """every pinyin reading of a Cyrillic word that segments fully into 1-3 Palladius syllables (empty if none)"""
    w = word.lower().replace("ё", "е")
    parts = [p for p in w.split("ъ") if p]
    rev = _table()
    out = set()

    def seg(s):
        if not s:
            return [[]]
        res = []
        for k in range(1, min(6, len(s)) + 1):
            if s[:k] in rev:
                for rest in seg(s[k:]):
                    res.append([s[:k]] + rest)
        return res

    per = []
    for p in parts:
        segs = [x for x in seg(p) if x]
        if not segs:
            return frozenset()
        per.append(segs)
    for combo in itertools.product(*per):
        sylls = [s for part in combo for s in part]
        if 1 <= len(sylls) <= 3:
            for py in itertools.product(*[sorted(rev[s]) for s in sylls]):
                out.add("".join(py))
    return frozenset(out)


def readings(name):
    """pinyin versions of a Cyrillic name (each word read by Palladius), at most 30; [] if any word does not segment"""
    words = [w for w in re.split(r"[\s,.\-]+", name) if w]
    per = [sorted(to_pinyin(w)) for w in words]
    if not words or any(not p for p in per):
        return []
    return [" ".join(c) for c in itertools.islice(itertools.product(*per), 30)]
