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
    """kanji spelling -> romaji readings (JMnedict surnames, given names, place names, unclassified; EDRDG, CC BY-SA)"""
    import gzip
    out = {}
    with gzip.open(os.path.join(DATA, "jmnedict_names.tsv.gz"), "rt", encoding="utf-8") as f:
        for line in f:
            kb, rs = line.rstrip("\n").split("\t")
            out[kb] = rs.split()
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
        out["name"] |= {key(r) for r in names.get(f, ())}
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
    """romaji keys a kanji / kana segment can be read as (all sources)"""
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


def is_japanese(name):
    """kana anywhere, or kanji only: the caller decides with context (country JP) whether a kanji-only name is
    Japanese; this returns True for kana and for kanji names when no Chinese reading would be expected"""
    return bool(KANA.search(name or ""))


STRENGTH = {"kakasi": 0, "name": 1, "chars": 2}     # pykakasi's main reading > a JMnedict name reading > char combos


def _src(k, by):
    return min((STRENGTH[s] for s, keys in by.items() if k in keys), default=None)


def fit_detail(jname, latin):
    """(mode, source) where mode is 'full' / 'initials' and source the weaker of the surname's and the given name's
    reading sources ('kakasi', 'name', 'chars'); (None, None) if no reading fits"""
    from .han import latin_parts
    words, inits = latin_parts(latin)
    wkeys = [key(w) for w in words]
    best = None
    for sur, given in split_name(jname):
        bs, bg = readings_by_source(sur), readings_by_source(given)
        rs, rg = set().union(*bs.values()), set().union(*bg.values())
        if not rs or not rg:
            continue
        found = []
        if len(wkeys) >= 2:
            for i in range(len(wkeys)):
                if wkeys[i] not in rs:
                    continue
                rest = key("".join(w for k_, w in enumerate(words) if k_ != i))
                if rest in rg:
                    found.append(("full", max(_src(wkeys[i], bs), _src(rest, bg))))
        if len(wkeys) == 1 and inits and wkeys[0] in rs:
            hits = [_src(r, bg) for r in rg if r[:1] == inits[0]]
            if hits:
                found.append(("initials", max(_src(wkeys[0], bs), min(hits))))
        if len(wkeys) == 1 and not inits:
            for a in rs:
                for b in rg:
                    if a + b == wkeys[0] or b + a == wkeys[0]:
                        found.append(("full", max(_src(a, bs), _src(b, bg))))
        for m, sv in found:
            if best is None or (sv, m != "full") < (best[1], best[0] != "full"):
                best = (m, sv)
    if best is None:
        return None, None
    return best[0], {v: k for k, v in STRENGTH.items()}[best[1]]


def fit(jname, latin):
    """'full' / 'initials' if some reading of the name spells the Latin name, else None"""
    return fit_detail(jname, latin)[0]


def partial(jname, latin):
    """'SURNAME_ONLY' / 'CONFLICT' when a Latin word is a reading of the surname but the rest does not fit; else None"""
    from .han import latin_parts
    words, inits = latin_parts(latin)
    wkeys = [key(w) for w in words]
    for sur, given in split_name(jname):
        rs = readings(sur)
        for i, w in enumerate(wkeys):
            if w in rs and len(sur) >= 1 and len(w) >= 2:
                return "SURNAME_ONLY" if len(wkeys) == 1 and not inits else "CONFLICT"
    return None
