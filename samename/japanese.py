"""Japanese names: kanji / kana <-> romaji (oxjob #2844, EXPLORE § 11).

A Japanese name in kanji has no single reading: 聡明 is the word "soumei" but the name Toshiaki. Readings come from:
  - JMnedict (EDRDG, CC BY-SA 4.0): readings of ~400K surname / given-name spellings (聡明 Toshiaki, 剛志 Tsuyoshi),
  - pykakasi (MIT; its dictionary reads many names as names: 義徳 Yoshinori, 横手 Yokote),
  - Unihan kJapaneseKun / kJapaneseOn and KANJIDIC2's readings incl. nanori (name-only readings), per character,
    with rendaku (the voicing of a non-initial character: 田 ta -> da in 山田 Yamada) and the small-tsu doubling
    (学 gaku -> gak-, 一 ichi -> ip- before p).
Romaji is compared through a key that folds the usual spelling differences: long vowels (Satou / Sato / Satoh / Satō
/ Satoo), Kunrei vs Hepburn (Tuyoshi / Tsuyoshi, Syun / Shun), n / m before b, m, p (Honma / Homma), the apostrophe
after n (Ken'ichi / Kenichi).

    fit(kanji_or_kana_name, latin_name) -> 'full' / 'initials' / None
"""
import functools
import itertools
import os
import re
import sys

from .text import DATA, fold

KANJI = re.compile(r"[㐀-鿿]")
KANA = re.compile(r"[぀-ヿ]")
MAX_COMBOS = 400


def key(romaji):
    """romaji -> comparison key"""
    s = fold(romaji).replace("'", "").replace("-", "")
    s = re.sub(r"[^a-z]", "", s)
    for a, b in (("sya", "sha"), ("syu", "shu"), ("syo", "sho"), ("tya", "cha"), ("tyu", "chu"), ("tyo", "cho"),
                 ("zya", "ja"), ("zyu", "ju"), ("zyo", "jo"), ("jya", "ja"), ("jyu", "ju"), ("jyo", "jo"),
                 ("si", "shi"), ("ti", "chi"), ("tu", "tsu"), ("zi", "ji"), ("di", "ji"), ("du", "zu")):
        s = s.replace(a, b)
    s = re.sub(r"(?<![sc])hu", "fu", s)              # Kunrei hu = fu, but not Hepburn shu / chu
    s = s.replace("shhi", "shi").replace("cchi", "tchi")
    s = re.sub(r"m(?=[bmp])", "n", s)
    s = re.sub(r"oh(?=[^aeiou]|$)", "o", s)
    s = re.sub(r"(?<=[ou])u", "", s)          # ou, uu -> o, u
    s = re.sub(r"oo", "o", s)
    s = re.sub(r"(?<=e)i(?=[^aeiou]|$)", "", s)   # ei -> e (Kei / Ke is rare; Shinsei / Shinse)
    s = re.sub(r"([aeiou])\1", r"\1", s)         # aa, ii, ee
    return s


@functools.lru_cache(maxsize=1)
def _kakasi():
    import pykakasi
    return pykakasi.kakasi()


@functools.lru_cache(maxsize=1)
def _unihan():
    """kanji -> set of romaji readings (Unihan kJapaneseKun / kJapaneseOn, lowercase, okurigana dropped)"""
    out = {}
    path = os.path.join(DATA, "unihan_japanese.tsv")
    for line in open(path, encoding="utf-8"):
        ch, reads = line.rstrip("\n").split("\t")
        out[ch] = set(reads.split())
    return out


@functools.lru_cache(maxsize=1)
def _names():
    """kanji spelling -> romaji readings, space-separated (JMnedict surnames, given names, place names, unclassified; EDRDG, CC BY-SA)"""
    import gzip
    out = {}
    with gzip.open(os.path.join(DATA, "jmnedict_names.tsv.gz"), "rt", encoding="utf-8") as f:
        for line in f:
            kb, rs = line.rstrip("\n").split("\t")
            out[kb] = rs                      # split when read: lists took 50 MB more (#3973)
    return out


RENDAKU = {"k": "g", "s": "z", "t": "d", "h": "b", "f": "b", "c": "j"}


def _char_readings(ch, first):
    rs = set(_unihan().get(ch, ()))
    out = set(rs)
    if not first:
        for r in rs:
            if r[:1] in RENDAKU:
                out.add(RENDAKU[r[0]] + r[1:])
            if r[:1] == "h":
                out.add("p" + r[1:])
    for r in list(out):                            # 学 gaku -> gak (gakko), 一 ichi -> it / ip (Ippei)
        if len(r) > 2 and r[-1] in "uit" and r[-2] in "ktc":
            out.add(r[:-1] if r[-2] != "c" else r[:-2] + "t")
    return out


@functools.lru_cache(maxsize=1)
def _variants():
    """kanji -> its standard forms, for the variant kanji names use (﨑 崎, 髙 高, 栁 柳): Unihan kZVariant,
    kSemanticVariant, kSimplifiedVariant (data/kanji_variants.tsv)"""
    out = {}
    path = os.path.join(DATA, "kanji_variants.tsv")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            a, bs = line.rstrip("\n").split("\t")
            out[a] = bs.split()
    return out


def readings_by_source(segment):
    """{'name': keys from JMnedict, 'kakasi': pykakasi's reading, 'chars': per-character combinations}"""
    names, var = _names(), _variants()
    forms = [segment]
    if segment not in names:
        alts = [[c] + var.get(c, []) for c in segment]
        n = 1
        for a in alts:
            n *= len(a)
        if 1 < n <= 16:
            forms += ["".join(x) for x in itertools.product(*alts)][1:]
    out = {"name": set(), "kakasi": set(), "chars": set()}
    k = _kakasi()
    for f in forms:
        out["name"] |= {key(r) for r in names.get(f, "").split()}
        whole = "".join(x["hepburn"] for x in k.convert(f))
        if whole:
            out["kakasi"].add(key(whole))
        chars = [c for c in f if KANJI.match(c) or KANA.match(c)]
        if chars and all(KANJI.match(c) for c in chars) and len(chars) <= 4:
            per = [sorted(_char_readings(c, i == 0)) or [""] for i, c in enumerate(chars)]
            n = 1
            for p_ in per:
                n *= max(1, len(p_))
            if n <= MAX_COMBOS:
                out["chars"] |= {key("".join(c)) for c in itertools.product(*per)}
    for v in out.values():
        v.discard("")
    return out


def readings(segment):
    """romaji keys a kanji / kana segment can be read as (name and kakasi sources, plus per-character combinations
    when there are few); matching uses fit_detail(), which searches every per-character reading without a cap"""
    return set().union(*readings_by_source(segment).values())


def split_name(name):
    """(surname, given) candidates of a kanji / kana name: by space or comma if present, else every split"""
    s = re.sub(r"[\s　]+", " ", (name or "").strip())
    if re.search(r"[ ,、・]", s):
        parts = [p for p in re.split(r"[ ,、・]+", s) if p]
        if len(parts) == 2:
            return [(parts[0], parts[1])]
    chars = re.sub(r"[ ,、・]", "", s)
    return [(chars[:i], chars[i:]) for i in range(1, len(chars))]


@functools.lru_cache(maxsize=1)
def _kinds():
    """kanji spelling -> 's' (surname), 'g' (given name) or 'sg', by JMnedict's name types (EDRDG, CC BY-SA)"""
    import gzip
    with gzip.open(os.path.join(DATA, "jmnedict_kinds.tsv.gz"), "rt", encoding="utf-8") as f:
        return {k: sys.intern(v) for k, v in (line.rstrip("\n").split("\t") for line in f)}


def order_evidence(first, second):
    """> 0: the parts look surname first (田中 徹); < 0: given name first (徹 田中); 0: no telling (both can be either)"""
    a, b = _kinds().get(first, ""), _kinds().get(second, "")

    def score(sur, given):
        return ("s" in sur) - (sur == "g") + ("g" in given) - (given == "s")
    return score(a, b) - score(b, a)


def _given_first(name):
    """[(surname, given, sure)] with the parts swapped, for a name printed as two parts with a space (徹 田中; #3973,
    samename's japanese_given_first switch), else []. Not when the parts look surname first (本山 智博). After a comma the
    order is known (田中, 徹), and an unspaced name is printed surname first."""
    import samename
    parts = re.split(r"[\s　]+", (name or "").strip())
    if not samename.FEATURES.get("japanese_given_first") or len(parts) != 2 or re.search("[,、・，]", name):
        return []
    e = order_evidence(*parts)
    return [] if e > 0 else [(parts[1], parts[0], e < 0)]


def _swapped_surname_ok(sur, word, sure):
    """may the Latin word be the surname of a name read given name first? Without a sign of the order (kana, or two parts
    that can both be either) it must be a word used almost only as a surname (Sawada 0.97; not Shin 0.75); a one-character
    surname must not be spelled as a Chinese surname (佳 王 / K. Oh, 婷 安 / T. An: han.given_first's work)."""
    from . import dialect, swaps
    if len(sur) == 1 and word in dialect._surname_spellings():
        return False
    return sure or (swaps.surname_share(word) or 0) >= 0.9


def _orders(name):
    """[(surname, given, None)] as printed, then [(surname, given, sure)] given name first"""
    return [(s, g, None) for s, g in split_name(name)] + _given_first(name)


def is_japanese(name):
    """kana anywhere, or kanji only: the caller decides with context (country JP) whether a kanji-only name is
    Japanese; this returns True for kana and for kanji names when no Chinese reading would be expected"""
    return bool(KANA.search(name or ""))


STRENGTH = {"kakasi": 0, "name": 1, "chars": 2}     # pykakasi's main reading > a JMnedict name reading > char combos


@functools.lru_cache(maxsize=4096)
def _char_keys(ch, first):
    return frozenset(key(r) for r in _char_readings(ch, first)) - {""}


def _chars_spell(segment, target):
    """can the romaji key `target` be spelled as one reading per kanji of the segment, in order (any reading of any
    character, no cap: 真 = makoto, shin, ma, sane ...)"""
    var = _variants()
    # islice, not list(...)[1:16]: the product doubles per variant character, and a long kanji string (an affiliation
    # in a name field) built millions of forms to keep 15 (730 s for one pair, 9 Dec 2026)
    forms = itertools.islice(itertools.product(*[[c] + var.get(c, []) for c in segment]), 1, 16)
    for form in [segment] + ["".join(x) for x in forms]:
        chars = [c for c in form if KANJI.match(c)]
        if not chars or len(chars) != len(form):
            continue

        @functools.lru_cache(maxsize=None)
        def go(i, j):
            if i == len(chars):
                return j == len(target)
            return any(target.startswith(r, j) and go(i + 1, j + len(r)) for r in _char_keys(chars[i], i == 0))
        if go(0, 0):
            return True
    return False


def _source(segment, k, by):
    """the strongest source that reads `segment` as romaji key k, or None"""
    for src in ("kakasi", "name"):
        if k in by[src]:
            return STRENGTH[src]
    return STRENGTH["chars"] if _chars_spell(segment, k) else None


def _given_initial_ok(segment, letter, by):
    if any(r[:1] == letter for src in ("kakasi", "name") for r in by[src]):
        return STRENGTH["name"]
    chars = [c for c in segment if KANJI.match(c)]
    if chars and any(r[:1] == letter for r in _char_keys(chars[0], True)):
        return STRENGTH["chars"]
    return None


def fit_detail(jname, latin):
    """(mode, source): mode 'full' / 'initials'; source the weaker of the surname's and given name's reading sources
    ('kakasi', 'name', 'chars'); (None, None) if no reading fits"""
    from .han import _misread, latin_parts
    words, inits = latin_parts(latin)
    wkeys = [key(w) for w in words]
    best = None
    for sur, given, swapped in _orders(jname):
        bs, bg = _by(sur), _by(given)
        found = []
        if len(wkeys) >= 2:
            for i in range(len(wkeys)):
                if swapped is not None and not _swapped_surname_ok(sur, words[i], swapped) or _misread(sur, words[i], "japanese"):
                    continue
                a = _source(sur, wkeys[i], bs)
                if a is None:
                    continue
                rest = key("".join(w for k_, w in enumerate(words) if k_ != i))
                b = _source(given, rest, bg)
                if b is not None:
                    found.append(("full", max(a, b)))
        if len(wkeys) == 1 and inits and not _misread(sur, words[0], "japanese") and (swapped is None or _swapped_surname_ok(sur, words[0], swapped)):
            a = _source(sur, wkeys[0], bs)
            b = _given_initial_ok(given, inits[0], bg) if a is not None else None
            if b is not None:
                found.append(("initials", max(a, b)))
        if len(wkeys) == 1 and not inits and swapped is None:       # one glued word: both orders are tried below already
            w = wkeys[0]
            for p_ in range(2, len(w) - 1):
                for x, y in ((w[:p_], w[p_:]), (w[p_:], w[:p_])):
                    a = _source(sur, x, bs)
                    b = _source(given, y, bg) if a is not None else None
                    if b is not None:
                        found.append(("full", max(a, b)))
        for m, sv in found:
            if best is None or (sv, m != "full") < (best[1], best[0] != "full"):
                best = (m, sv)
    if best is None:
        return None, None
    return best[0], {v: k for k, v in STRENGTH.items()}[best[1]]


@functools.lru_cache(maxsize=4096)
def _by(segment):
    """name / kakasi readings of a segment (the per-character readings are searched, not listed)"""
    names, var = _names(), _variants()
    forms = [segment]
    if segment not in names:
        alts = [[c] + var.get(c, []) for c in segment]
        n = 1
        for a in alts:
            n *= len(a)
        if 1 < n <= 16:
            forms += ["".join(x) for x in itertools.product(*alts)][1:]
    out = {"name": set(), "kakasi": set()}
    k = _kakasi()
    for f in forms:
        out["name"] |= {key(r) for r in names.get(f, "").split()}
        whole = "".join(x["hepburn"] for x in k.convert(f))
        if whole:
            out["kakasi"].add(key(whole))
    return {k_: v - {""} for k_, v in out.items()}


def fit(jname, latin):
    """'full' / 'initials' if some reading of the name spells the Latin name, else None"""
    return fit_detail(jname, latin)[0]


def partial(jname, latin):
    """'SURNAME_ONLY' / 'CONFLICT' when a Latin word is a reading of the surname but the rest does not fit; else None"""
    from .han import _misread, latin_parts
    words, inits = latin_parts(latin)
    wkeys = [key(w) for w in words]
    for sur, given, swapped in _orders(jname):
        bs = _by(sur)
        for word, w in zip(words, wkeys):
            if swapped is not None and not _swapped_surname_ok(sur, word, swapped) or _misread(sur, word, "japanese"):
                continue
            if len(w) >= 2 and _source(sur, w, bs) is not None:
                return "SURNAME_ONLY" if len(wkeys) == 1 and not inits else "CONFLICT"
    return None
