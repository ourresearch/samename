"""When to read a Chinese name in Cantonese or Hokkien instead of Mandarin (oxjob #2844, EXPLORE § 7).

Han characters <-> Latin byline (the Han name is known, e.g. a faculty list or a repository's native-script copy):
  - Mandarin first: if pinyin or a Taiwanese romanization (samename.han) fits this seat, or ANY other seat on the same
    byline, no dialect reading is used (the one judged collision: 鄭永齊 / "W C Tseng" beside a pinyin seat).
  - Cantonese: VARIANT when a byline word is not valid Hanyu Pinyin (Opus: 85 / 85 judged the same name); TYPO-level
    when every word is pinyin (8 / 9, the rest unsure). No place needed: most rescues were Hong Kong-style names at
    mainland-listed units (Ho-fung Leung, Anthony Yiu-Ho Woo).
  - Hokkien: as Cantonese (VARIANT with a non-pinyin word). Measured on 23,430 ORCID records that state a Han and a
    Latin name (EXPLORE § 8): no place needed. A dialect fit resting on one initial plus a spare Western word is TYPO-level (Stan Z. Li).
  - Mixed (Singapore / Malaysia): dialect surname + pinyin given name spelled out (吴慧盈 = Huiying Goh): VARIANT with a
    non-pinyin word, TYPO-level without. Other mixes (Cantonese surname + Wade-Giles given) joined different names.
Latin <-> Latin (no Han characters): a dialect surname switch (Chan / Chen, Wong / Huang, Tan / Chen) only when the
  seat's place is HK, MO, SG, MY, PH, ID or BN AND one spelling is not valid pinyin (P one ORCID 3, N co-authors 0;
  ungated N joined 635 pairs). Wong is both 黃 and 王: the rule asks only for some shared surname character.
"""
import functools
import os

from . import han
from .text import DATA, is_pinyin

CANTONESE_PLACES = {"HK", "MO"}
HOKKIEN_PLACES = {"SG", "MY", "PH", "ID", "BN"}      # used by latin_surnames only


def non_pinyin_word(latin):
    words, _ = han.latin_parts(latin)
    return any(not is_pinyin(w) for w in words)


def han_latin(han_name, latin, hints=None, byline=()):
    """level ('MANDARIN' / 'VARIANT' / 'TYPO') and system for a Han name vs a Latin byline name, else (None, None).
    byline: the other Latin names on the same work (for the Mandarin-first rule)."""
    f = han.fits(han_name, latin)
    if {"pinyin", "taiwan"} & set(f):
        return "MANDARIN", "pinyin" if "pinyin" in f else "taiwan"
    if any(han.fit(han_name, o, "pinyin") or han.fit(han_name, o, "taiwan") for o in byline if o != latin):
        return None, None
    shape = non_pinyin_word(latin)
    for system in ("cantonese", "hokkien"):
        if system in f:
            one_initial = f[system] == "initials+extra" and len(han.latin_parts(latin)[1]) < 2
            strong = shape and not one_initial      # "Stan Z. Li" (李论): one initial + a spare word is weak
            return ("VARIANT" if strong else "TYPO"), system
    # Singapore / Malaysian pattern: dialect surname + pinyin given name, spelled out (吴慧盈 = Huiying Goh)
    chars = tuple(c for c in han_name if han.HAN.match(c))
    if 2 <= len(chars) <= 4:
        words, inits = han.latin_parts(latin)
        for s1 in ("cantonese", "hokkien"):
            if not inits and han._fit(chars, words, inits, s1, "pinyin") == "full":
                return ("VARIANT" if shape else "TYPO"), f"{s1}+pinyin"
    return None, None


@functools.lru_cache(maxsize=1)
def _surname_spellings():
    chars = open(os.path.join(DATA, "han_surnames.txt"), encoding="utf-8").read().split()
    m = {}
    for ch in chars:
        for system in han.SYSTEMS:
            for sp in han.spellings(ch, system):
                m.setdefault(sp, set()).add((ch, system))
    return m


def latin_surnames(a, b, hints_a=None, hints_b=None):
    """'VARIANT' if two Latin surname tokens can spell one Han surname character in Mandarin and a dialect, under the
    place and shape gate; else None"""
    if a == b or is_pinyin(a) and is_pinyin(b):
        return None
    places = {((h or {}).get("country") or "").upper() for h in (hints_a, hints_b)}
    if not places & (CANTONESE_PLACES | HOKKIEN_PLACES):
        return None
    m = _surname_spellings()
    ca, cb = m.get(a, set()), m.get(b, set())
    shared = {c for c, _ in ca} & {c for c, _ in cb}
    systems = {s for c, s in ca | cb if c in shared}
    return "VARIANT" if shared and systems & {"cantonese", "hokkien"} else None
