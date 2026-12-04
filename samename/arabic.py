"""Arabic-script names (Arabic, Persian, Urdu) <-> Latin bylines (oxjob #2844, EXPLORE § 18).

Arabic writes consonants and long vowels, not short vowels, so a name has many Latin spellings (محمد = Muhammad,
Mohammed, Mohamed, Muhammed) and no reading is "the" romanization. This module asks whether a Latin word can be
produced from an Arabic word: each Arabic letter emits one of its usual Latin spellings (LETTERS, from the common
romanization conventions: ALA-LC / DIN 31635 without diacritics, plus English and French popular spellings), short
vowels (a e i o u, at most two letters) may be inserted between emissions, and a consonant may be doubled (shadda:
Muhammad's mm). A word-initial alef or ʿayn must emit a vowel (أحمد is Ahmed, never Hamid). The article ال is al / el /
ul / nothing, and may stand as its own Latin word ("Al Rashid").

    word_fits(arabic_word, latin_word) -> bool
    fit(arabic_name, latin_name) -> 'full' / 'partial' / 'initials' / None
"""
import functools
import itertools
import re

from .text import fold

ARABIC = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
VOWELS = "aeiou"
LETTERS = {
    "ب": ["b", "p"], "ت": ["t"], "ث": ["th", "s", "t"], "ج": ["j", "g", "dj", "dsch", "zh"], "ح": ["h"],
    "خ": ["kh", "h", "x", "ch", "j"], "د": ["d"], "ذ": ["dh", "z", "d", "th"], "ر": ["r"], "ز": ["z"],
    "س": ["s", "ss"], "ش": ["sh", "ch", "sch", "s"], "ص": ["s", "ss"], "ض": ["d", "dh", "z"], "ط": ["t"],
    "ظ": ["z", "dh", "th", "d"], "ع": ["", "a", "e", "i", "o", "u"], "غ": ["gh", "g", "r"], "ف": ["f", "ph"],
    "ق": ["q", "k", "g", "c", "kh", "gh"], "ك": ["k", "c", "ck"], "ل": ["l"], "م": ["m"], "ن": ["n"],
    "ه": ["h", ""], "و": ["w", "v", "u", "o", "ou", "oo", "ow"], "ي": ["y", "i", "ee", "e", "ei", "ai", "ie"],
    "ا": ["a", "aa", "e", "", "i", "o"], "أ": ["a", "e", "o", "u", "i", ""], "إ": ["i", "e", ""], "آ": ["a", "aa"],
    "ء": [""], "ئ": ["", "e", "i", "y", "a"], "ؤ": ["", "u", "o", "w"], "ة": ["a", "ah", "at", "e", "eh", ""],
    "ى": ["a", "i", "y", "e", ""],
    # Persian / Urdu
    "پ": ["p"], "چ": ["ch", "c", "tch"], "ژ": ["zh", "j", "z"], "گ": ["g"], "ک": ["k", "c"], "ی": ["y", "i", "ee", "e", ""],
    "ہ": ["h", ""], "ۃ": ["a", "ah"], "ٹ": ["t"], "ڈ": ["d"], "ڑ": ["r"], "ں": ["n", ""], "ے": ["e", "ai", "ay"],
    # Kurdish (Sorani)
    "ێ": ["e", "ê", "ey"], "ۆ": ["o", "w"], "ڕ": ["r", "rr"], "ڵ": ["l", "ll"], "ە": ["a", "e", "h", ""], "ڤ": ["v", "f"],
    "ھ": ["h"], "ۇ": ["u", "o"], "ك": ["k", "c", "ck"],
}
INITIAL_VOWEL = {"ا", "أ", "إ", "آ", "ع"}
SUN = set("تثدذرزسشصضطظلن")     # after the article's ل, a sun letter absorbs it: الرحمن = (a)r-rahman, Errami
TITLES = re.compile(r"^(?:أ\.?\s?م\.?\s?د|أ\.?\s?د|ا\.?\s?د|م\.?\s?م|م\.?\s?د|د|م|أ|دكتور|الدكتور|الأستاذ|الاستاذ|"
                    r"استاذ|أستاذ|مهندس|المهندس|دكتر|مهندس|پروفسور)(?:\.\s*|\s+|$)")


def _norm(word):
    """Arabic word without diacritics (harakat, shadda, tatweel)"""
    return re.sub(r"[ً-ٰٟـ]", "", word)


@functools.lru_cache(maxsize=200000)
def word_fits(aword, lword):
    """can the Latin word (folded) be produced from the Arabic word?"""
    a = _norm(aword)
    lat = re.sub(r"[^a-z]", "", fold(lword))
    if not a or not lat:
        return False
    starts = [0]
    if a.startswith("ال") and len(a) > 3:              # article: al / el / ul / nothing
        a2 = a[2:]
        for art in ("al", "el", "ul", "as", "ad", "ar", "an", "at", "az", "ash", "ed", "er", "es"):
            if lat.startswith(art) and _go(a2, lat[len(art):], 0, 0, True):
                return True
        return _go(a2, lat, 0, 0, False)
    return _go(a, lat, 0, 0, False)


def _go(a, lat, i0, j0, after_article):
    @functools.lru_cache(maxsize=None)
    def go(i, j):
        if i == len(a):
            rest = lat[j:]
            return len(rest) <= 2 and all(c in VOWELS for c in rest)       # a final short vowel (Mohamed-o? -a)
        ch = a[i]
        alts = LETTERS.get(ch)
        if alts is None:
            return False
        if i == 0 and ch in INITIAL_VOWEL and not after_article:
            alts = [x for x in alts if x]                                   # a word-initial alef / ʿayn is a vowel
        elif ch == "ل" and i > 0 and a[i - 1] == "ا" and i + 1 < len(a) and a[i + 1] in SUN:
            alts = alts + [""]                                              # sun-letter assimilation
        elif ch in ("ي", "ی") and i > 0 and j > 0 and lat[j - 1] in "ie":
            alts = alts + [""]                                              # long i written once: عيسى = Issa
        elif ch == "و" and i > 0 and j > 0 and lat[j - 1] in "uo":
            alts = alts + [""]                                              # long u written once (not محمود = Mohamed)
        for e in alts:
            if not lat.startswith(e, j):
                continue
            k = j + len(e)
            # optional doubling of a consonant (shadda) and up to two inserted short vowels
            ks = {k}
            if e and e[-1] not in VOWELS and lat[k:k + 1] == e[-1]:
                ks.add(k + 1)
            for k2 in list(ks):
                for n in (1, 2):
                    if all(c in VOWELS for c in lat[k2:k2 + n]) and len(lat[k2:k2 + n]) == n:
                        ks.add(k2 + n)
            if any(go(i + 1, x) for x in ks):
                return True
        return False
    return go(i0, j0)


def latin_words(name):
    """Latin words of a byline, with a separate article joined to the next word (Al Rashid -> alrashid)"""
    from .han import latin_parts
    words, inits = latin_parts(name)
    out, k = [], 0
    while k < len(words):
        if words[k] in ("al", "el", "ul", "ad", "ar", "as", "an", "at", "az", "ash", "ed", "er", "es") and k + 1 < len(words):
            out.append(words[k] + words[k + 1]); k += 2
        elif words[k] in ("abd", "abdul", "abdel", "abdal", "abou", "abu") and k + 1 < len(words):
            out.append(words[k] + words[k + 1]); k += 2              # Abdul Rahman = عبد الرحمن, Abu Bakr
        else:
            out.append(words[k]); k += 1
    return out, inits


def _merges(words, max_join):
    """the word list, and versions with consecutive words joined (up to max_join words into one)"""
    out = [tuple(words)]
    n = len(words)
    if n > 6:
        return out
    for k in range(n):
        for size in range(2, max_join + 1):
            if k + size <= n:
                out.append(tuple(words[:k]) + ("".join(words[k:k + size]),) + tuple(words[k + size:]))
    return out


def fit(aname, lname):
    """'full': every Arabic word and every Latin word pair up; 'partial': the Arabic first name pairs, and the rest of
    one side has a part the other leaves out (a father's or grandfather's name, or one family name); 'initials': the
    Latin side's words pair (first name included) and its initials stand for unpaired Arabic words; None otherwise"""
    name = TITLES.sub("", aname.strip())
    awords = [w for w in re.split(r"[\s,،/]+", name) if ARABIC.search(w)]
    joined, k = [], 0
    while k < len(awords):
        if awords[k] in ("عبد", "أبو", "ابو", "بن", "بو") and k + 1 < len(awords):
            joined.append(awords[k] + awords[k + 1]); k += 2       # عبد الرحمن, بن علي
        else:
            joined.append(awords[k]); k += 1
    lwords, inits = latin_words(lname)
    if not joined or not lwords:
        return None
    best = None
    for A in _merges(joined, 3):
        for L in _merges(lwords, 2):
            if len(L) > len(A) + 1:
                continue
            m = _pair(A, L)
            if m is None:
                continue
            pa, pl = m
            rest_a = [A[p] for p in range(len(A)) if p not in pa]
            rest_l = [L[p] for p in range(len(L)) if p not in pl]
            if not rest_a and not rest_l and not inits:
                return "full"
            if 0 not in pa:
                continue                                    # the person's own first name must be there
            if inits and len(inits) <= len(rest_a) and not rest_l:
                best = best or "initials"
            elif not inits and (not rest_l or (len(rest_l) == 1 and not rest_a)):
                best = best or "partial"
    return best


def _pair(A, L):
    """a one-to-one pairing of as many Latin words as possible with Arabic words; (arabic indexes, latin indexes) when
    every Latin word but at most one pairs, else None"""
    best = None
    for perm in itertools.permutations(range(len(A)), min(len(A), len(L))):
        pa, pl = set(), set()
        for n, p in enumerate(perm):
            if word_fits(A[p], L[n]):
                pa.add(p); pl.add(n)
        if len(pl) >= len(L) - 1 and pl and (best is None or len(pl) > len(best[1])):
            best = (pa, pl)
            if len(pl) == len(L):
                break
    if best and len(L) >= 2 and len(best[1]) < len(L) and len(best[1]) < 2:
        return None
    return best
