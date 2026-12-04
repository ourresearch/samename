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
