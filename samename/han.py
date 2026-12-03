"""Han-script name <-> Latin byline name, through one romanization system at a time (oxjob #2844).

Systems: 'pinyin' (every reading pypinyin knows, as #2579's han_romanized), 'taiwan' (#2579 romanization.py:
Wade-Giles, Gwoyeu Romatzyh, Tongyong, passport surnames), 'cantonese' (data/han_cantonese.csv: Unihan Jyutping ->
Hong Kong and Macau spellings), 'hokkien' (data/han_hokkien.csv: ChhoeTaigi POJ -> Singapore / Malaysia / Philippine
spellings). A Latin name fits when one word spells the Han surname (first 1 or 2 characters) and the rest spell the
given-name characters in order, in full (Tai Man, Tai-man, Taiman) or as initials (T.M., TM), with at most one extra
Western given name ("Ivan W.H. Fung" for 冯颖匡).
"""
import csv
import functools
import os
import re

from .text import DATA, fold

HAN = re.compile(r"[㐀-鿿\U00020000-\U0003134f]")
SYSTEMS = ("pinyin", "taiwan", "cantonese", "hokkien")


@functools.lru_cache(maxsize=1)
def _tables():
    t = {s: {} for s in SYSTEMS}
    for name in ("cantonese", "hokkien"):
        for r in csv.DictReader(open(os.path.join(DATA, f"han_{name}.csv"), encoding="utf-8")):
            t[name].setdefault(r["char"], set()).update(r["spellings"].split())
    for r in csv.DictReader(open(os.path.join(DATA, "han_pinyin.csv"), encoding="utf-8")):
        t["pinyin"].setdefault(r["char"], set()).update(r["spellings"].split())
        t["taiwan"].setdefault(r["char"], set()).update(r["taiwan"].split())
    return t


def spellings(ch, system):
    return _tables()[system].get(ch, set())


def _spell(chars, s, system):
    """can string s be spelled as one spelling per char, in order"""
    @functools.lru_cache(maxsize=None)
    def go(i, j):
        if i == len(chars):
            return j == len(s)
        return any(s.startswith(sp, j) and go(i + 1, j + len(sp)) for sp in spellings(chars[i], system))
    return bool(s) and go(0, 0)


def _initials(chars, inits, system):
    return len(chars) == len(inits) and all(any(sp[:1] == c for sp in spellings(ch, system))
                                            for ch, c in zip(chars, inits))


def latin_parts(name):
    """(words, initials) of a Latin name, in order. Initials: 'W.H.', 'W', or 2-3 capitals with no vowel ('WH');
    'HO' (a surname in capitals) stays a word."""
    words, inits = [], []
    for raw in re.split(r"[\s,;]+", name or ""):
        raw = raw.strip("-")
        letters = re.sub(r"[^A-Za-z]", "", fold(raw))
        if not letters:
            continue
        if ("." in raw and len(letters) <= 3) or len(letters) == 1 or \
                (raw.isupper() and 2 <= len(letters) <= 3 and not re.search("[aeiouy]", letters.lower())):
            inits += list(letters.lower())
        else:
            words += [w for w in re.split(r"[^a-z]+", fold(raw)) if w]
    return words, inits


def fit(han, latin, system):
    """'full' / 'initials' (+ '+extra' when one Western given name is left over) if the Latin name spells the Han
    name in this system, else None"""
    chars = tuple(c for c in han if HAN.match(c))
    if not 2 <= len(chars) <= 4:
        return None
    words, inits = latin_parts(latin)
    for sl in ((1, 2) if len(chars) >= 3 else (1,)):
        sur, given = chars[:sl], chars[sl:]
        for k, w in enumerate(words):
            if not _spell(sur, w, system):
                continue
            rest = words[:k] + words[k + 1:]
            for extra in (False, True):
                r = rest[1:] if extra else rest
                if extra and not rest:
                    continue
                tag = "+extra" if extra else ""
                if not inits and r and _spell(given, "".join(r), system):
                    return "full" + tag
                if not r and inits and _initials(given, inits, system):
                    return "initials" + tag
                if len(r) == 1 and inits and _spell(given[:1], r[0], system) and _initials(given[1:], inits, system):
                    return "initials" + tag
    return None


def fits(han, latin):
    """{system: mode} for every system the Latin name fits"""
    return {s: m for s in SYSTEMS if (m := fit(han, latin, s))}
