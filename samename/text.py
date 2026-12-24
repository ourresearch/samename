"""Shared text helpers: folding and tokens (oxjob #2844)."""
import functools
import os
import re
import unicodedata

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
_EXTRA = str.maketrans({"ı": "i", "ł": "l", "Ł": "l", "ø": "o", "Ø": "o", "đ": "d", "Đ": "d", "ð": "d", "þ": "th",
                        "æ": "ae", "œ": "oe", "ß": "ss"})


def fold(s):
    """lowercase ASCII-ish form: accents and marks dropped, a few letters spelled out (ß -> ss, æ -> ae)"""
    s = unicodedata.normalize("NFKC", s or "").lower().translate(_EXTRA)   # lower first: capitals Ð Æ Œ Þ were dropped
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def tokens(name):
    """folded Latin-letter tokens of a printed name, in order (apostrophes inside a word dropped: D'Anna -> danna)"""
    name = re.sub(r"(?<=\w)['’ʼ`´](?=\w)", "", name or "")
    return [t for t in re.split(r"[^a-z]+", fold(name)) if t]


@functools.lru_cache(maxsize=1)
def _pinyin_re():
    syl = sorted(open(os.path.join(DATA, "pinyin_syllables.txt")).read().split(), key=len, reverse=True)
    return re.compile("(?:" + "|".join(syl) + "){1,3}")


def is_pinyin(token):
    """a folded token spelled as 1-3 Hanyu Pinyin syllables (Xiangyang, Hu, Zhiming)"""
    return bool(_pinyin_re().fullmatch(token.replace("ü", "v")))


class SortedTable:
    """Read-only str -> str lookup over the bytes of a "key<tab>value" file sorted by key (UTF-8 byte order), by binary
    search. It costs the size of the file; a dict of the same rows costs 5-10 times that, in every process. That ran the
    Databricks SQL function out of memory (oxjob #3973)."""

    def __init__(self, data, header=False):
        self._d = data if data.endswith(b"\n") else data + b"\n"
        self._start = data.index(b"\n") + 1 if header else 0

    def __bool__(self):
        return len(self._d) > self._start

    def get(self, key, default=None):
        d, k = self._d, key.encode("utf-8", "surrogatepass")
        lo, hi = self._start, len(d)                       # both always at the start of a line (or the end)
        while lo < hi:
            i = d.rfind(b"\n", lo, (lo + hi) // 2) + 1 or lo
            j = d.index(b"\t", i)
            row = d[i:j]
            if row == k:
                return d[j + 1:d.index(b"\n", j)].decode("utf-8")
            if row < k:
                lo = d.index(b"\n", j) + 1
            else:
                hi = i
        return default

    def __contains__(self, key):
        return self.get(key) is not None
