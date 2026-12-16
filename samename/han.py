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
import unicodedata

from .text import DATA, fold

HAN = re.compile(r"[㐀-鿿\U00020000-\U0003134f]")
HANGUL = re.compile("[\uac00-\ud7a3]")
HAN_OR_HANGUL = re.compile("[\u3400-\u9fff\U00020000-\U0003134f\uac00-\ud7a3]")
SYSTEMS = ("pinyin", "taiwan", "cantonese", "hokkien")


@functools.lru_cache(maxsize=1)
def _tables():
    t = {s: {} for s in SYSTEMS + ("korean",)}
    for r in csv.reader(open(os.path.join(DATA, "korean_spellings.tsv"), encoding="utf-8"), delimiter="\t"):
        t["korean"][r[0]] = set(r[1].split())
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


def repair(name):
    """undo common byline damage: HTML entities (L&uuml; Hao), a spacing diaeresis next to its vowel (L¨u), camelCase
    joins (JunjunWu), and the same name printed twice in one string (Haiqing Xu Haiqing Xu)"""
    import html
    s = html.unescape(name or "")
    s = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", s)                 # (Popova), (Y2-rated Researcher)
    s = re.sub(r"\bM[ªº]\s*", "María ", s)                         # Mª José = María José
    s = re.sub(r"(?i)(?<![\w])(?:prof|professor|dr|mr|mrs|ms|miss|sir|dame|rev|hon|assoc|asst|emeritus|phd|"
               r"md\.?d)\.?(?![\w])", " ", s)                    # titles (Md = Muhammad kept); generation marks: generation.py (#3593)
    import samename
    if not samename.FEATURES.get("generation_marks"):                     # the switch off: strip them as before #3593
        s = re.sub(r"(?i)(?<![\w])(?:jr|sr|ii|iii|iv)\.?(?![\w])", " ", s)
    s = re.sub(r"¨([aeiouAEIOU])", lambda m: m.group(1) + "\u0308", s)
    s = re.sub(r"([aeiouAEIOU])¨", lambda m: m.group(1) + "\u0308", s)
    s = unicodedata.normalize("NFC", s)
    s = _camel_caps(s)
    s = re.sub(r"(?<=[a-z])(?=[A-Z][a-z])", " ", s)
    parts = s.split()
    if len(parts) >= 4 and len(parts) % 2 == 0 and parts[:len(parts) // 2] == parts[len(parts) // 2:]:   # not Chen Chen
        s = " ".join(parts[:len(parts) // 2])
    return s


CAMEL_CAPS = re.compile(r"\b((?:[A-Z][a-z]+){2,3})([A-Z]{2,})\b")


def _camel_caps(s):
    """#3490 gap 4: pinyin syllables in camel case with the surname glued on in capitals ('WanGuoHOU' = Wan Guo HOU, for
    侯万国): split the capitals off when they spell a Chinese surname and the camel-case part is pinyin; only with
    samename's camel_caps switch"""
    import samename
    if not samename.FEATURES.get("camel_caps") or not CAMEL_CAPS.search(s):
        return s
    from .dialect import _surname_spellings
    from .text import is_pinyin

    def split(m):
        given, sur = m.group(1), m.group(2)
        if sur.lower() in _surname_spellings() and is_pinyin(given.lower()):
            return given + " " + sur
        return m.group(0)
    return CAMEL_CAPS.sub(split, s)


import contextvars
_ALLCAPS = contextvars.ContextVar("allcaps", default=False)

SHORT_NAMES = {"ng", "ho", "lee", "lim", "tan", "ong", "koh", "goh", "teo", "yeo", "lau", "lam", "kim", "kai", "ian",
               "eva", "ana", "max", "tom", "joe", "bob", "amy", "ali", "ben", "dan", "sam", "kay", "roy", "guy", "jim",
               "abe", "ito", "oh", "ko", "yi", "an", "al", "ho", "som", "raj", "ram"}


def _caps_initials(raw, letters):
    """'AG', 'EJ', 'ZL' in capitals are run-together initials; 'LEE', 'MA', 'WU', 'NG', 'JUN' are names. A capital token
    of 2-3 letters is a name word when it is valid pinyin, a common short name, or used as a surname in >= 60% of its
    uses; else initials (token frequency does not tell: 'AG' itself is printed in 11K names, as initials)"""
    if not (raw.isupper() and 2 <= len(letters) <= 3):
        return False
    t = letters.lower()
    if len(t) == 3 and re.search("[aeiouy]", t) and _ALLCAPS.get():
        return False                                   # HAE RIM KIM: syllables of an all-capitals name
    if t in SHORT_NAMES:
        return False
    from . import swaps
    from .text import is_pinyin
    if is_pinyin(t):
        return False
    share = swaps.surname_share(t)
    return not (share is not None and share >= 0.6)


DIGRAPHS = {"yu", "ju", "iu", "ye", "je", "ya", "ja", "yo", "jo", "zh", "ch", "sh", "kh", "ts"}


def _digraph_initial(raw):
    """'Yu.', 'Ju.', 'Ye.', 'Xi.', 'Chr.': an abbreviated part (a capital and one or two small letters, then a dot) read
    as one prefix initial, not as two or three initials; only with samename's variant_initials switch"""
    import samename
    return samename.FEATURES.get("variant_initials") and bool(re.fullmatch(r"[A-Z][a-z]{1,2}\.", raw))


_FORCE_CAPS = contextvars.ContextVar("force_caps", default=False)


def caps_initial_tokens(name):
    """#3502 (samename switch caps_initials): the raw tokens of a mixed-case name that may be capital initials printed
    together ('Loftin, KA', 'ME Cissé', 'Allott, TEH'): capitals only, no dot, 2-3 letters (4 with no vowel: 'HJGM'),
    in a name that also has lower-case letters, and not before a comma (there it is the surname: 'SEKI, Tetsuo').
    Most such tokens are surnames printed in capitals ('Xiang ZHAO', 'WANG Di'), so samename reads them this way only
    as a second reading, when the first gives worse than COMPATIBLE."""
    name = repair(name)
    name = re.sub(r"(?<=\w)['’ʼ`´](?=\w)", "", name or "")
    if not re.search("[a-z]", fold(name)) or not re.search("[a-z]", name):
        return frozenset()
    head, comma, tail = name.partition(",")
    out = set()
    for raw in re.split(r"[\s,;]+", tail if comma else name):
        raw = raw.strip("-")
        letters = re.sub(r"[^A-Za-z]", "", fold(raw))
        if raw.isupper() and "." not in raw and (
                2 <= len(letters) <= 3 or (len(letters) == 4 and not re.search("[aeiouy]", letters))):
            out.add(raw)
    if out and not comma:   # 'Fatma Zehra TAN', 'Khalida ALİ': a 3-letter syllable printed last is a surname in capitals
        words = [r.strip("-") for r in re.split(r"[\s,;]+", name) if re.sub(r"[^A-Za-z]", "", fold(r))]
        for t in list(out):
            low = re.sub(r"[^a-z]", "", fold(t))
            if len(low) == 3 and re.fullmatch("[^aeiou][aeiou][^aeiou]|[aeiou][^aeiou][aeiou]", low) \
                    and (words[-1] == t or len([w for w in words if w != t and len(w) > 1 and not w.isupper()]) >= 2):
                out.discard(t)
    if out:                 # 'MA Yu', 'LI Wei', 'Jian LV', 'KIM Min-ho': an East Asian surname beside an East Asian given name
        from . import KOREAN_SURNAMES, LU, _syllable_sets, dialect
        py, ko = _syllable_sets()
        rest = [w for raw in re.split(r"[\s,;]+", name) if raw.strip("-") not in out
                for w in re.split(r"[^a-z]+", fold(raw)) if len(w) >= 2]
        chinese = rest and all(_syl_word(w, py) for w in rest)
        korean = rest and all(_syl_word(w, ko) for w in rest)
        out = {t for t in out if not ((chinese and (fold(t) in dialect._surname_spellings() or fold(t) in LU))
                                      or (korean and fold(t) in KOREAN_SURNAMES))}
    return frozenset(out)


def _syl_word(w, syls):
    """w is one, two or three syllables of the set, each with a vowel (Wei, Yushen, Minho)"""
    @functools.lru_cache(maxsize=None)
    def go(j, k):
        if j == len(w):
            return True
        return k < 3 and any(w[j:e] in syls and re.search("[aeiouy]", w[j:e]) and go(e, k + 1)
                             for e in range(j + 1, min(len(w), j + 6) + 1))
    return go(0, 0)


def latin_parts(name):
    """(words, initials) of a Latin name, in order. Initials: 'W.H.', 'W', or 2-3 capitals with no vowel ('WH');
    'HO' (a surname in capitals) stays a word."""
    words, inits = [], []
    name = repair(name)
    _ALLCAPS.set(bool(re.search("[A-Z]", name)) and name == name.upper())
    forced = caps_initial_tokens(name) if _FORCE_CAPS.get() else ()
    name = re.sub(r"(?<=\w)['’ʼ`´](?=\w)", "", name or "")     # D’Anna, Dement’ev, O'Brien: one word
    for raw in re.split(r"[\s,;]+", name):
        raw = raw.strip("-")
        letters = re.sub(r"[^A-Za-z]", "", fold(raw))
        if not letters:
            continue
        if _digraph_initial(raw):
            inits.append(letters.lower())                          # Yu. / Ju. / Ye.: one Cyrillic initial
            continue
        if ("." in raw and len(letters) <= 3) or len(letters) == 1 or _caps_initials(raw, letters) or raw in forced:
            inits += list(letters.lower())
        else:
            words += [w for w in re.split(r"[^a-z]+", fold(raw)) if w]
    return words, inits


def _fit(chars, words, inits, sur_sys, given_sys):
    """mode if one word spells the surname in sur_sys and the rest spell the given name in given_sys"""
    cands = [(w, words[:k] + words[k + 1:], inits) for k, w in enumerate(words)]
    cands += [(c, words, inits[:k] + inits[k + 1:]) for k, c in enumerate(inits)]     # one-letter surname: Weinan E
    for sl in ((1, 2) if len(chars) >= 3 else (1,)):
        sur, given = chars[:sl], chars[sl:]
        for w, rest, ins in cands:
            if not _spell(sur, w, sur_sys):
                continue
            # at most one Western given name anywhere among the other words (Kit Yu Karen Chan, Ivan W.H. Fung)
            options = [(rest, "")] + [(rest[:d] + rest[d + 1:], "+extra") for d in range(len(rest))]
            for r, tag in options:
                if r and _spell(given, "".join(r), given_sys):
                    if not ins:
                        return "full" + tag
                    if len(ins) == 1:
                        return "full+extra"                   # one spare initial: Zongbao K. Zhao
                if not r and ins and _initials(given, ins, given_sys):
                    return "initials" + tag
                if len(r) == 1 and ins and _spell(given[:1], r[0], given_sys) and _initials(given[1:], ins, given_sys):
                    return "initials" + tag
    return None


def fit(han, latin, system):
    """'full' / 'initials' (+ '+extra' when one Western given name is left over) if the Latin name spells the Han
    name in this system, else None. system 'korean' also reads Hangul syllables."""
    rx = HAN_OR_HANGUL if system == "korean" else HAN
    chars = tuple(c for c in han if rx.match(c))
    if not 2 <= len(chars) <= 4:
        return None
    words, inits = latin_parts(latin)
    return _fit(chars, words, inits, system, system)


def fit_mixed(han, latin):
    """(surname system, given-name system, mode) when the surname is spelled in one system and the given name in
    another (Singapore / Malaysia: 吴慧盈 = Huiying Goh, Hokkien Goh + pinyin Huiying), else None"""
    chars = tuple(c for c in han if HAN.match(c))
    if not 2 <= len(chars) <= 4:
        return None
    words, inits = latin_parts(latin)
    for s1 in SYSTEMS:
        for s2 in SYSTEMS:
            if s1 != s2 and (m := _fit(chars, words, inits, s1, s2)):
                return s1, s2, m
    return None


def fits(han, latin):
    """{system: mode} for every system the Latin name fits"""
    return {s: m for s in SYSTEMS if (m := fit(han, latin, s))}


def partial(han, latin, systems=SYSTEMS):
    """When the full name does not fit: 'SURNAME_ONLY' (the Latin name is just the surname), 'COMPATIBLE' (surname
    plus initials whose first letter starts a reading of the first given character: 石琴琴 / Q. Shi), 'CONFLICT' (the
    surname fits, the given parts do not), or None (no surname fit)."""
    rx = HAN_OR_HANGUL if "korean" in systems else HAN
    chars = tuple(c for c in han if rx.match(c))
    if not 2 <= len(chars) <= 4:
        return None
    words, inits = latin_parts(latin)
    for sl in ((1, 2) if len(chars) >= 3 else (1,)):
        sur, given = chars[:sl], chars[sl:]
        for k, w in enumerate(words):
            if not any(_spell(sur, w, s) for s in systems):
                continue
            rest = words[:k] + words[k + 1:]
            if not rest and not inits:
                return "SURNAME_ONLY"
            if not rest and given and any(sp[:1] == inits[0] for s in systems for sp in spellings(given[0], s)):
                return "COMPATIBLE"
            return "CONFLICT"
    return None
