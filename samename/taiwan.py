"""Latin names written in Taiwanese or older romanizations of Mandarin, read as Hanyu Pinyin (oxjob #2844, gap 3 from
#3490): 'Chih-Wei Chang' = Zhang Zhiwei, 'Nien-Chu Lai' = Lai Nianzhu, 'Po-Wei Lee' = Li Bowei. Han characters vs
these spellings already worked (han.py's 'taiwan' system); this is the Latin vs Latin case.

Table: data/taiwan_syllables.tsv (build/taiwan_syllables.py; #2579's romanization.py: Wade-Giles, Tongyong Pinyin,
Taiwanese passport surname spellings; Gwoyeu Romatzyh is left out here: its jang / ju / jy spellings are Korean and
English name words in Latin bylines). Reading a name: every word of 2+ letters splits into at most two syllables of
the table (fewest syllables first, as #2579's to_pinyin), each read as every pinyin syllable it can stand for; at most
32 pinyin names per printed name.
"""
import collections
import csv
import functools
import itertools
import os
import re

from .text import DATA, is_pinyin

SYSTEMS = ("wade_giles", "tongyong", "tw_surname")


@functools.lru_cache(maxsize=1)
def _reverse():
    rev = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(DATA, "taiwan_syllables.tsv"), encoding="utf-8"), delimiter="\t"):
        for s in SYSTEMS:
            for sp in r[s].split():
                rev[sp].add(r["pinyin"])
    return {k: frozenset(v) for k, v in rev.items()}


@functools.lru_cache(maxsize=1 << 16)
def to_pinyin(token, limit=16, max_syl=2):
    """'chihwei' -> ('zhiwei', 'chiwei', ...): the pinyin strings a romanized word can stand for (fewest syllables)"""
    rev, n = _reverse(), len(token)
    best = [0] + [99] * n
    for i in range(1, n + 1):
        best[i] = min([best[j] + 1 for j in range(max(0, i - 7), i) if best[j] < 99 and token[j:i] in rev] or [99])
    if best[n] > max_syl:
        return ()
    after = [99] * n + [0]
    for i in range(n - 1, -1, -1):
        after[i] = min([after[j] + 1 for j in range(i + 1, min(n, i + 7) + 1) if after[j] < 99 and token[i:j] in rev]
                       or [99])
    out = []

    def go(i, acc):
        if len(out) >= limit:
            return
        if i == n:
            out.append("".join(acc))
            return
        for j in range(i + 1, min(n, i + 7) + 1):
            if token[i:j] in rev and len(acc) + 1 + after[j] == best[n]:
                for p in sorted(rev[token[i:j]]):
                    go(j, acc + [p])
    go(0, [])
    return tuple(dict.fromkeys(out))


@functools.lru_cache(maxsize=1)
def _syllables():
    return frozenset(open(os.path.join(DATA, "pinyin_syllables.txt")).read().split())


def table_spelling(w):
    """a word the table reads as pinyin other than itself, and not one pinyin syllable: 'nien' (nian; is_pinyin
    splits it ni-en), 'lee' (li), 'chih' (zhi), 'hungchun' (hongchun); not 'rui' or 'chang' (pinyin as printed)"""
    tp = to_pinyin(w)
    return bool(tp) and w not in tp and w not in _syllables()


@functools.lru_cache(maxsize=1)
def _wade_giles():
    out = set()
    for r in csv.DictReader(open(os.path.join(DATA, "taiwan_syllables.tsv"), encoding="utf-8"), delimiter="\t"):
        out.update(r["wade_giles"].split())
    return frozenset(out)


@functools.lru_cache(maxsize=1 << 16)
def wade_giles_word(w):
    """the word splits into one or two Wade-Giles syllables ('chicheng' = chi + cheng; not 'zhiwei', 'bowei', 'lian')"""
    wg = _wade_giles()
    return w in wg or any(w[:k] in wg and w[k:] in wg for k in range(1, len(w)))


def pinyin_shaped(words):
    """2-3 words (2+ letters), each Hanyu Pinyin and none a Taiwanese table spelling, and at least one that Wade-Giles
    cannot spell (zh, b, x, q, -ong, -ian ...): a name to read the other against. 'Chi-Cheng Lai' is also Wade-Giles, so
    it is no anchor: Chih / Chi stay apart (#3500's judge was unsure of them)"""
    w = [x for x in words if len(x) >= 2]
    return 2 <= len(w) <= 3 and all(is_pinyin(x) and not table_spelling(x) for x in w) \
        and not all(wade_giles_word(x) for x in w)


def readings(words, inits):
    """pinyin names (word lists) a Chinese-shaped non-pinyin Latin name can stand for: 2-3 words (hyphen parts count
    as words), at least one not pinyin, every word readable; () otherwise"""
    if not 2 <= len(words) <= 4 or len(inits) > 1:
        return ()
    # some word must be a Taiwanese table spelling (table_spelling): 'nien', 'lee', 'chih'
    if not any(table_spelling(w) for w in words):
        return ()
    opts = []
    for w in words:
        o = list(dict.fromkeys(([w] if w in _syllables() else []) + list(to_pinyin(w)) + ([w] if is_pinyin(w) else [])))
        if not o:
            return ()
        opts.append(o)
    return tuple(list(c) for c in itertools.islice(itertools.product(*opts), 32))
