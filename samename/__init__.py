"""samename: are two printed personal names renderings of the same name? (oxjob #2844)

    from samename import compare
    r = compare("Khilola Alimova", "Alimova, Xilola", {"country": "UZ"})
    r.level, r.reasons      # 'VARIANT', ['xh: x/kh/h (Central Asian / Cyrillic origin)']

Scope (Nick, 3 Dec 2026): same NAME, not same person. Levels, strongest first:
  EXACT         the same string
  FOLD_EQUAL    the same parts after case, accents, punctuation and order (Wang, Wei / Wei Wang; Inês / Ines)
  VARIANT       every part pairs up, some through a known variant: romanization swaps (#2597), given-name variants
                (nicknames, Wikidata), Catalan / Castilian forms, Ukrainian / Russian forms (#2186), x / kh / h,
                Han characters through pinyin, Taiwanese, Cantonese or Hokkien readings
  TYPO          as VARIANT, but some part only through a likely typo (rare spelling one edit from a common one;
                surname one edit apart, same first letter, 4+ letters, #1893)
  COMPATIBLE    no part conflicts, but one side has less: initials for a full name, a missing middle name
  SURNAME_ONLY  the surnames agree and one side has no given name at all
  CONFLICT      the surnames agree, given names that cannot be the same (Xiangyang / Xiangrong; J. / K.)
  DIFFERENT     no surname agreement
How likely each level is for one person vs two (likelihood ratios) is measured on OpenAlex pairs, not set here:
see the oxjob's calibration. Rarity (how many people share a name) is separate: rarity().
Zero LLM calls.
"""
import collections
import re
import unicodedata

from . import catalan, dialect, han, swaps, xh
from .text import fold, tokens

LEVELS = ["EXACT", "FOLD_EQUAL", "VARIANT", "TYPO", "COMPATIBLE", "SURNAME_ONLY", "CONFLICT", "DIFFERENT"]
RANK = {lv: i for i, lv in enumerate(LEVELS)}
Result = collections.namedtuple("Result", "level reasons")

CYR = re.compile(r"[Ѐ-ӿ]")
OTHER_SCRIPT = re.compile(r"[Ͱ-Ͽ֐-ۿ฀-๿ᄀ-ᇿ぀-ヿ가-힯]")


KANA = re.compile(r"[\u3040-\u30ff]")


def _script(name):
    if KANA.search(name) and not re.search(r"[A-Za-z]", name):
        return "kana"                                   # Japanese (kana, or kana mixed with kanji)
    if han.HANGUL.search(name) and not re.search(r"[A-Za-z]", name):
        return "hangul"
    if re.search(r"[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]", name) and not re.search(r"[A-Za-z]", name):
        return "arabic"
    if han.HAN.search(name) and not re.search(r"[A-Za-z]", name):
        return "han"
    if CYR.search(name):
        return "cyrillic"
    if OTHER_SCRIPT.search(name):
        return "other"
    return "latin"


OPTIONAL = {"md", "mohd", "muhd", "bin", "binti", "bt", "bte"}   # "Md" (Muhammad); Malay bin / binti, printed or not
LU = {"lv", "lyu", "lu", "lue", "lui"}           # 吕 Lü: Lv / Lyu / Lu / Lue


def _parts(name):
    """(words, initials) in Latin letters; words of 2+ letters, initials single letters ('W.H.' -> w, h)"""
    words, inits = han.latin_parts(name)
    if len(words) > 2:                                # "Md", "binti" are not given names (particles stay: Al-Assaf joins)
        drop = OPTIONAL - ({"bin"} if len(words) < 4 else set())   # "bin" in Yan-Bin Liu / Su Bin Lee is a syllable
        words = [w for w in words if w not in drop] or words
    return [w for w in words if len(w) >= 2] + [], inits + [w for w in words if len(w) == 1]


def _ordered(name):
    """the name's parts in printed order: [(token, is_initial)]"""
    out = []
    for raw in re.split(r"[\s,;]+", re.sub(r"(?<=\w)['’ʼ`´](?=\w)", "", han.repair(name))):
        raw = raw.strip("-")
        letters = re.sub(r"[^A-Za-z]", "", fold(raw))
        if not letters:
            continue
        if ("." in raw and len(letters) <= 3) or len(letters) == 1 or han._caps_initials(raw, letters):
            out += [(c, True) for c in letters.lower()]
        else:
            out += [(w, len(w) == 1) for w in re.split(r"[^a-z]+", fold(raw)) if w]
    return out


PARTICLES = {"de", "da", "do", "dos", "das", "del", "della", "di", "du", "van", "von", "der", "den", "ter", "la", "le",
             "el", "al", "y", "e", "i"}


def _first_given(name, surname):
    """the first given part in printed order: after the comma in "Family, Given", else the first part that is not the
    paired surname (or a piece of it when it was joined), a particle or an optional word"""
    order = _ordered(name.split(",", 1)[1]) if "," in name and _ordered(name.split(",", 1)[1]) else _ordered(name)
    for t, ini in order:
        if t == surname or (not ini and len(t) >= 2 and t in surname and len(surname) > len(t)) \
                or (not ini and (t in PARTICLES or t in OPTIONAL or t == "thi")):   # Vietnamese Thị marks the given name
            continue
        return t, ini
    return None


def _first_given_clash(a, b, sa, sb):
    """True when both names show a first given part and those two cannot be the same, and neither appears anywhere
    on the other side: Alexey Spirin / Semyon A. Spirin (the A. is a middle initial), Mirtes Lima / N. M. Lima"""
    fa, fb = _first_given(a, sa), _first_given(b, sb)
    if not fa or not fb:
        return False
    (x, xi), (y, yi) = fa, fb
    if xi or yi:
        if x[0] == y[0]:
            return False
    elif x == y or _given_rel(x, y)[0] is not None or x.startswith(y) or y.startswith(x):
        return False
    words_a = {t for t, i in _ordered(a) if not i}
    words_b = {t for t, i in _ordered(b) if not i}
    return not ((not xi and x in words_b) or (not yi and y in words_a))


import contextvars
_FIRST_GIVEN = contextvars.ContextVar("first_given", default=())     # first given parts of the pair being compared
_PRINTED = contextvars.ContextVar("printed", default=frozenset())     # words as printed (not glued by _joins)
_ORIGIN = contextvars.ContextVar("origin", default=False)             # the pair looks Cyrillic / Central Asian origin
_SURPOS = contextvars.ContextVar("surpos", default=None)              # (last word, paired surname, words) per side

OCR = [("rn", "m"), ("cl", "d"), ("vv", "w"), ("li", "h"), ("ri", "n"), ("in", "m"), ("ni", "m"), ("ii", "u")]
# multi-letter OCR confusions (letter shapes that scanners read as one another); one-letter ones are one edit anyway


def _middle_typo(x, y):
    """a middle-name part with a typo (Nick, 3 Dec 2026: one letter, plus OCR confusions): 4+ letters, same first
    letter, not two valid pinyin syllables, one Damerau edit apart or one OCR confusion apart (Mufarej / Mufarrej,
    Hernandez / Hemandez)"""
    if min(len(x), len(y)) < 4 or x[0] != y[0] or swaps.both_pinyin(x, y):
        return False
    lo, hi = sorted((x, y), key=len)
    if (len(x) == len(y) and x[:-1] == y[:-1] and {x[-1], y[-1]} <= {"a", "o", "e"}) or \
            (hi[:-1] == lo and hi[-1] in "ae"):
        return False                                   # gendered forms are two names: Francisco / Francisca, Martin / Martina
    if swaps._damerau1(x, y):
        return True
    for a, b in OCR:
        for u, v in ((x, y), (y, x)):
            k = u.find(a)
            while k >= 0:
                if u[:k] + b + u[k + len(a):] == v:
                    return True
                k = u.find(a, k + 1)
    return False


_UKRU = None


def _ukru_latin(x, y):
    global _UKRU
    if _UKRU is None:
        import csv, os
        from .text import DATA
        _UKRU = {(r[0], r[1]) for r in csv.reader(open(os.path.join(DATA, "ukru_latin_given.tsv"), encoding="utf-8"),
                                                  delimiter="\t")}
    a, b = swaps.family_key(x, "cyrillic"), swaps.family_key(y, "cyrillic")
    return (min(a, b), max(a, b)) in _UKRU


def _hg(x, y):
    """Ukrainian г is h in Ukrainian romanization, g in Russian-style (Horbachova / Gorbachova, Hennadiy / Gennadiy):
    equal once h and g are one letter, 4+ letters; used only with the Cyrillic-origin gate of samename.xh"""
    return x != y and len(x) == len(y) >= 4 and x.replace("h", "g") == y.replace("h", "g") and not swaps.both_pinyin(x, y)


def _surname_rel(x, y):
    """relation of two surname words: 0 exact, 2 variant, 3 typo, None"""
    if x == y:
        return 0, "exact"
    if {x, y} <= {"lv", "lyu", "lu"} and {x, y} & {"lv", "lyu"}:
        return 2, "Lü (Lv / Lyu / Lu)"
    ok, how = swaps.same_name(x, y)
    if ok:
        return 2, f"swaps:{how}"
    if xh.token_pair(x, y):
        return 2, "xh?"           # confirmed by the name-level x / h gate below
    if _hg(x, y):
        return 2, "hg?"           # Ukrainian г as h / g: confirmed by the Cyrillic-origin gate
    if len(x) >= 4 and len(y) >= 4 and x[0] == y[0] and swaps._damerau1(x, y) and not swaps.both_pinyin(x, y):
        return 3, "surname one edit (#1893)"           # not two pinyin surnames: Qian / Quan
    return None, ""


def _given_rel(x, y):
    """relation of two given-name words: 0 exact, 2 variant, 3 typo, None"""
    if x == y:
        return 0, "exact"
    ok, how = swaps.same_name(x, y)
    if ok:
        return (1 if how in ("fold", "fold_gap") else 2), f"swaps:{how}"
    if swaps.both_pinyin(x, y):
        return None, "pinyin guard"
    if swaps.is_variant(x, y):
        return 2, "given-name variant (#2597 table)"
    if catalan.variant(x, y):
        return 2, "Catalan / Castilian form"
    if _ukru_latin(x, y):
        return 2, "Ukrainian / Russian form (#2186 table, romanized)"
    if xh.token_pair(x, y):
        return 2, "xh?"
    if _hg(x, y):
        return 2, "hg?"
    if swaps.likely_typo(x, y):
        return 3, "typo by frequency (#2597)"
    return None, ""


def _joins(words):
    """the word list plus versions with two adjacent words joined (Min Biao / Minbiao); none for long names"""
    out = [words]
    if len(words) > 6:
        return out
    for i in range(len(words) - 1):
        out.append(words[:i] + [words[i] + words[i + 1]] + words[i + 2:])
    if len(words) <= 5:                                    # Amir Hasan Ahmadzadeh Nanva: two joins
        for i in range(len(words) - 1):
            for j in range(i + 2, len(words) - 1):
                out.append(words[:i] + [words[i] + words[i + 1]] + words[i + 2:j] + [words[j] + words[j + 1]] + words[j + 2:])
    return out


SURNAME_MIN_SHARE = 0.10     # a word printed as a surname in < 10% of its uses (Peter 5.7%, John 5.3%) is not a surname anchor


def _surname_candidates(name, words):
    """indexes of words that can be the surname: the words before a comma ("Smith, John"), else any word that is
    used as a surname often enough (or too rare to know)"""
    out = []
    if "," in name:                                   # a preference, not a rule: "Shuyuan, Zhang" exists too
        head = tokens(name.split(",")[0])
        out = [k for k, w in enumerate(words) if w in head]
    for k, w in enumerate(words):
        share = swaps.surname_share(w)
        if k not in out and w != "thi" and (share is None or share >= SURNAME_MIN_SHARE):   # Vietnamese Thị: never a surname
            out.append(k)
    out = out or list(range(len(words)))
    if len(out) > 4:          # a whole byline printed as one name: comma head, first and last words only
        keep = [k for k in out if k in (0, len(words) - 1)] + [k for k in out[:2] if k not in (0, len(words) - 1)]
        out = keep[:4]
    return out


def _latin(a, b, hints_a, hints_b):
    r = _latin_try(a, b, hints_a, hints_b, all_words=False)
    if r.level == "DIFFERENT" and r.reasons == ["surnames do not agree"]:
        r2 = _latin_try(a, b, hints_a, hints_b, all_words=True)   # Maite Liz-Otero / Maite Liz: Liz is mostly a given name
        if RANK[r2.level] <= RANK["COMPATIBLE"]:     # only a reading that fits; Peter Jones / Peter Smith stays DIFFERENT
            return Result(r2.level, r2.reasons + ["surname is a word mostly used as a given name"])
    return r


def _latin_try(a, b, hints_a, hints_b, all_words):
    wa, ia = _parts(a)
    wb, ib = _parts(b)
    if not wa or not wb:
        return Result("DIFFERENT", ["no surname word"])
    xh_level = xh.compare(a, b, hints_a, hints_b)
    origin = xh_level == "VARIANT" or xh.origin_shape(a) or xh.origin_shape(b) or xh.origin_place(hints_a) \
        or xh.origin_place(hints_b)
    _ORIGIN.set(origin)
    _PRINTED.set(frozenset(wa) | frozenset(wb))
    best = None
    # an exact surname pairing, when there is one, rules out reading two other words as a surname with a typo
    exact_sur = any(x == y and (swaps.surname_share(x) or 0) >= 0.5          # a strongly surname-like exact pair
                    for i in (range(len(wa)) if all_words else _surname_candidates(a, wa))
                    for j in (range(len(wb)) if all_words else _surname_candidates(b, wb))
                    for x, y in [(wa[i], wb[j])])
    for ka, A in enumerate(_joins(wa)):                   # joined words may be the surname (Al-Assaf) or given (Minbiao)
        for kb, B in enumerate(_joins(wb)):
            for i in (range(len(A)) if all_words else _surname_candidates(a, A)):
                for j in (range(len(B)) if all_words else _surname_candidates(b, B)):
                    joined_a = ka > 0 and A[i] not in wa
                    joined_b = kb > 0 and B[j] not in wb
                    if joined_a and joined_b:                 # Zhang Wei / Zhang Wen glued on both sides: no
                        continue
                    r, why = _surname_rel(A[i], B[j])
                    if r is None or (why in ("xh?", "hg?") and not origin) or ((joined_a or joined_b) and r >= 3) \
                            or (exact_sur and r >= 3):
                        continue
                    _SURPOS.set(((wa[-1] if "," not in a else None, A[i], wa), (wb[-1] if "," not in b else None, B[j], wb)))
                    fa, fb = _first_given(a, A[i]), _first_given(b, B[j])
                    _FIRST_GIVEN.set(tuple(t for t, ini in (fa, fb) if t and not ini) if fa and fb else ())
                    cand = _align(A[:i] + A[i + 1:], ia, B[:j] + B[j + 1:], ib, r, why, xh_level)
                    if cand.level == "COMPATIBLE" and _first_given_clash(a, b, A[i], B[j]):
                        cand = Result("CONFLICT", cand.reasons + ["first given names clash (a middle initial matched)"])
                    if best is None or RANK[cand.level] < RANK[best.level]:
                        best = cand
    if best is None:
        if dialect.latin_surnames(wa[-1], wb[-1], hints_a, hints_b):
            return Result("VARIANT", ["dialect surname (place + non-pinyin gate)"])
        return Result("DIFFERENT", ["surnames do not agree"])
    return best


def _align(ga, ia, gb, ib, sur_rank, sur_why, xh_level):
    """level once the surnames are paired: ga / gb the other words, ia / ib the initials. Relation ranks:
    0 exact, 1 fold, 2 variant, 3 typo; the name's level is its weakest part."""
    reasons = [f"surname: {sur_why}"] if sur_rank >= 2 else []
    if not (ga or ia) or not (gb or ib):
        if (ga or ia) or (gb or ib):
            return Result("SURNAME_ONLY", reasons + ["one side has no given name"])
        return Result(["FOLD_EQUAL", "FOLD_EQUAL", "VARIANT", "TYPO"][sur_rank], reasons)
    worst = sur_rank
    pairs = []
    for x in ga:
        for y in gb:
            r, why = _given_rel(x, y)
            if r is not None and not (why == "xh?" and xh_level != "VARIANT") and not (why == "hg?" and not _ORIGIN.get()):
                pairs.append((r, x, y, why))
    pairs.sort()
    used_a, used_b = set(), set()
    for r, x, y, why in pairs:                       # strongest relations first, each word (by position) used once
        ix = next((k for k, w in enumerate(ga) if w == x and k not in used_a), None)
        iy = next((k for k, w in enumerate(gb) if w == y and k not in used_b), None)
        if ix is None or iy is None:
            continue
        used_a.add(ix); used_b.add(iy)
        worst = max(worst, r)
        if r >= 2:
            reasons.append(f"{x} / {y}: " + {"xh?": "x / kh / h (origin signal)", "hg?": "Ukrainian h / g (origin signal)"}.get(why, why))
    la = [w for k, w in enumerate(ga) if k not in used_a and w not in PARTICLES]   # a left-over "da" / "van" is no name
    lb = [w for k, w in enumerate(gb) if k not in used_b and w not in PARTICLES]
    # middle-name typos: only among parts left after the first given names paired (never the first given name)
    if (used_a or used_b) and la and lb:
        firsts, printed = set(_FIRST_GIVEN.get() or ()), _PRINTED.get()
        for x in list(la):
            if x in firsts or x not in printed:
                continue
            y = next((w for w in lb if w not in firsts and w in printed and _middle_typo(x, w)), None)
            if y is not None:
                la.remove(x); lb.remove(y)
                worst = max(worst, 3)
                reasons.append(f"{x} / {y}: middle-name typo (one letter or OCR)")
    ia, ib = list(ia), list(ib)
    partial = False
    printed = _PRINTED.get()
    by_initial = set()
    for words, inits in ((la, ib), (lb, ia)):        # an initial explains a leftover word with that first letter
        for w in list(words):
            if w[0] in inits and (not printed or w in printed):    # not a glued word: Jeong Wook / J. S.
                inits.remove(w[0]); words.remove(w); partial = True; by_initial.add(w)
    common = collections.Counter(ia) & collections.Counter(ib)
    ia = list((collections.Counter(ia) - common).elements())
    ib = list((collections.Counter(ib) - common).elements())
    # a full given name paired, and what is left is a word on one side and initials on the other: a middle initial
    # beside a second surname or middle name the other side leaves out (Diego H Useche / Diego Useche Reyes)
    # a word left over in the other name's surname position (its last word, no comma), away from the word paired as
    # its surname, is that name's real surname: Muhammet Şahal / Sahal M. Wali
    sp = _SURPOS.get()
    if sp:
        for left_words, (last, sur, words) in ((la, sp[0]), (lb, sp[1])):
            if last and last in left_words and sur in words and last in words \
                    and abs(words.index(last) - words.index(sur)) > 1:
                return Result("CONFLICT", reasons + [f"'{last}' stands in the surname place, unexplained"])
    left = la or lb
    if (used_a or common) and ((la and not lb and ib and not ia) or (lb and not la and ia and not ib)) \
            and all((swaps.surname_share(w) or 0) >= 0.3 for w in left) \
            and not set(left) & set(_FIRST_GIVEN.get() or ()):         # never the first given name: In-Kyung / Kyung
        return Result("COMPATIBLE", reasons + ["a middle initial and a second surname the other side leaves out"])
    # a full given name explained only by an initial, while the other side spells a different full given name:
    # Dorothy Bishop / D. Tim Bishop, John Smith / J. Robert Smith
    if by_initial and ((set(by_initial) & set(ga) and lb and not la) or (set(by_initial) & set(gb) and la and not lb)) \
            and not used_a:
        return Result("CONFLICT", reasons + [f"the full given names differ ({sorted(by_initial)} / {la or lb})"])
    if (la or ia) and (lb or ib):
        return Result("CONFLICT", reasons + [f"given parts that do not pair: {la + ia} / {lb + ib}"])
    if la or lb or ia or ib or partial:
        return Result("COMPATIBLE", reasons + ["initials or a missing part"])
    return Result(["FOLD_EQUAL", "FOLD_EQUAL", "VARIANT", "TYPO"][worst], reasons)


def compare(a, b, hints_a=None, hints_b=None):
    """Result(level, reasons) for two printed names. hints: {'country': ISO code, 'affiliation': text} per side."""
    a, b = unicodedata.normalize("NFC", a or "").strip(), unicodedata.normalize("NFC", b or "").strip()
    if not a or not b:
        return Result("DIFFERENT", ["empty"])
    if a == b:
        return Result("EXACT", [])
    sa, sb = _script(a), _script(b)
    if sa == "han" and sb == "han":
        ca, cb = han.HAN.findall(a), han.HAN.findall(b)
        if ca == cb or (sorted(ca) == sorted(cb) and len(re.split(r"[\s,]+", b.strip())) > 1
                        or sorted(ca) == sorted(cb) and len(re.split(r"[\s,]+", a.strip())) > 1):
            return Result("FOLD_EQUAL", ["same characters" + ("" if ca == cb else ", parts in the other order")])
        return Result("CONFLICT" if ca[:1] == cb[:1] else "DIFFERENT", ["Han names differ"])
    if {sa, sb} == {"han", "kana"} or (sa == sb == "kana"):
        from . import japanese
        k_, other = (a, b) if sa == "kana" else (b, a)
        rom = " ".join(x["hepburn"] for x in japanese._kakasi().convert(k_))
        if sa == sb == "kana":
            same = sorted(japanese.key(w) for w in rom.split()) == sorted(
                japanese.key(w) for w in " ".join(x["hepburn"] for x in japanese._kakasi().convert(other)).split())
            return Result("FOLD_EQUAL" if same else "DIFFERENT", ["kana compared as romaji"])
        return _japanese(other, rom, ["kana read as romaji"])
    if {sa, sb} == {"arabic", "latin"}:
        return _arabic(a if sa == "arabic" else b, b if sa == "arabic" else a)
    if "hangul" in (sa, sb) and ({sa, sb} & {"latin", "han"}):
        return _korean(a if sa == "hangul" else b, b if sa == "hangul" else a, "han" in (sa, sb))
    if "kana" in (sa, sb) and "latin" in (sa, sb):
        j, l = (a, b) if sa == "kana" else (b, a)
        return _japanese(j, l, [])
    if "han" in (sa, sb):
        h, l, hl = (a, b, hints_b) if sa == "han" else (b, a, hints_a)
        lv, system = dialect.han_latin(h, l, hl)
        mode = han.fits(h, l).get((system or "").split("+")[0], "")
        if lv and "initials" in mode:                   # the Latin side gives initials only: nothing conflicts, less said
            return Result("COMPATIBLE", [f"Han characters read in {system}, given name as initials"])
        if lv == "MANDARIN":
            return Result("VARIANT", [f"Han characters read in {system}"])
        if lv:
            return Result(lv, [f"Han characters read in {system}"])
        jr = _japanese(h, l, [])
        if RANK[jr.level] <= RANK["COMPATIBLE"]:
            return jr
        kr = _korean(h, l, False)
        if RANK[kr.level] <= RANK["COMPATIBLE"]:
            return kr
        part = han.partial(h, l) or (jr.level if jr.level != "DIFFERENT" else None) \
            or (kr.level if kr.level != "DIFFERENT" else None)
        if part:
            return Result(part, ["Han surname fits; given name " + {"SURNAME_ONLY": "absent", "COMPATIBLE": "as initials",
                                                                      "CONFLICT": "does not fit"}[part]])
        return Result("DIFFERENT", ["Latin name does not spell the Han name"])
    if "cyrillic" in (sa, sb):
        from . import ukru
        ok, how = ukru.same_person(_ukru_nt(), a, b, True)
        if ok:
            return Result("VARIANT", [f"Ukrainian / Russian / romanized forms (#2186: {how})"])
    if sa != "latin" or sb != "latin":
        a2 = _to_latin(a) if sa != "latin" else a
        b2 = _to_latin(b) if sb != "latin" else b
        if sorted(tokens(a2)) == sorted(tokens(b2)):
            return Result("FOLD_EQUAL", ["transliterated; same parts"])
        r = _latin(a2, b2, hints_a, hints_b)
        return Result(r.level if RANK[r.level] >= RANK["VARIANT"] else "VARIANT", r.reasons + ["transliterated"])
    if sorted(tokens(a)) == sorted(tokens(b)):
        return Result("FOLD_EQUAL", ["case, accents, punctuation or order"])
    if len(set(tokens(a))) == 1 and set(tokens(a)) == set(tokens(b)):
        return Result("FOLD_EQUAL", ["a single name printed once and twice (Humaizi / Humaizi Humaizi)"])
    best = _latin(a, b, hints_a, hints_b)
    if "(" in a or "(" in b:                          # Havlíková (Linhartová): the other surname, maiden or married
        for a2 in _paren_forms(a):
            for b2 in _paren_forms(b):
                r = _latin(a2, b2, hints_a, hints_b)
                if RANK[r.level] < RANK[best.level]:
                    best = Result(r.level, r.reasons + ["name in parentheses used"])
    return best


def _paren_forms(name):
    """the name with its parenthetical swapped in for the word before it, and kept beside it"""
    m = re.search(r"(\S+)\s*\(([^)]*)\)", name)
    if not m:
        return [name]
    return [name, name[:m.start()] + m.group(2) + name[m.end():], name.replace("(", " ").replace(")", " ")]


def _arabic(aname, latin):
    """Arabic-script name vs a Latin name (samename.arabic): every word pairs -> VARIANT; the Latin side gives fewer
    names (a father's name left out) or initials -> COMPATIBLE; some words pair, others do not -> CONFLICT"""
    from . import arabic
    mode = arabic.fit(aname, latin)
    if mode == "full":
        return Result("VARIANT", ["Arabic script read as Latin"])
    if mode in ("partial", "initials"):
        return Result("COMPATIBLE", ["Arabic script read as Latin; the Latin name gives fewer parts"])
    lw, _ = arabic.latin_words(latin)
    aw = [w for w in re.split(r"[\s,،]+", aname) if w]
    if any(arabic.word_fits(x, y) for x in aw for y in lw):
        return Result("CONFLICT", ["some Arabic and Latin words pair, others do not"])
    return Result("DIFFERENT", ["no Arabic word fits the Latin name"])


def _korean(kname, other, other_is_han):
    """Korean reading (Hangul syllables, or Hanja through Unihan kHangul) vs a Latin name, or Hangul vs Hanja"""
    if other_is_han:                                  # 김광훈 vs 金光勳: each Hanja has the Hangul syllable as a reading
        hs = han.HANGUL.findall(kname)
        cs = han.HAN.findall(other)
        ok = len(hs) == len(cs) and all(han.spellings(h, "korean") & han.spellings(c, "korean") and
                                        _hanja_reads(c, h) for h, c in zip(hs, cs))
        return Result("VARIANT" if ok else "DIFFERENT", ["Hanja read as Hangul" if ok else "Hangul and Hanja differ"])
    mode = han.fit(kname, other, "korean")
    if mode:
        if "initials" in mode:
            return Result("COMPATIBLE", ["Korean reading, given name as initials"])
        return Result("VARIANT", ["Korean reading"])
    part = han.partial(kname, other, ("korean",))
    if part:
        return Result(part, ["Korean surname reading fits" + ("" if part == "SURNAME_ONLY" else "; given name does not")])
    return Result("DIFFERENT", ["no Korean reading fits"])


def _hanja_reads(ch, hangul):
    import functools
    return hangul in _khangul().get(ch, ())


_KH = None


def _khangul():
    """Hanja -> its Hangul readings (Unihan kHangul), from data/korean_hanja.tsv"""
    global _KH
    if _KH is None:
        import csv, os
        from .text import DATA
        _KH = {}
        for r in csv.reader(open(os.path.join(DATA, "korean_hanja.tsv"), encoding="utf-8"), delimiter="\t"):
            _KH[r[0]] = set(r[1])
    return _KH


def _japanese(jname, latin, reasons):
    """Japanese reading of a kanji / kana name vs a Latin name (#2844 EXPLORE § 11, § 15): ANY reading counts (Nick,
    3 Dec: 真 is Makoto and Shin): pykakasi's, a JMnedict name reading, or any combination of per-character readings
    -> VARIANT; initials -> COMPATIBLE. The source stays in the reasons (per-character readings are weaker evidence:
    ORCID different-name pairs 0.44% vs 0.05% for pykakasi's reading)."""
    from . import japanese
    mode, src = japanese.fit_detail(jname, latin)
    if not mode:
        part = japanese.partial(jname, latin) if japanese.split_name(jname) else None
        if part:
            return Result(part, reasons + ["Japanese reading of the surname fits, the given name does not"
                                           if part == "CONFLICT" else "Japanese surname only"])
        return Result("DIFFERENT", reasons + ["no Japanese reading fits"])
    why = reasons + [f"Japanese reading ({src})"]
    if mode == "initials":
        return Result("COMPATIBLE", why + ["given name as initials"])
    return Result("VARIANT", why)


SERBIAN = str.maketrans({"ђ": "đ", "Ђ": "Đ", "ћ": "ć", "Ћ": "Ć", "љ": "lj", "Љ": "Lj", "њ": "nj", "Њ": "Nj",
                         "џ": "dž", "Џ": "Dž", "ј": "j", "Ј": "J", "ѓ": "ǵ", "ќ": "ḱ", "ѕ": "dz"})


def _to_latin(name):
    """non-Latin script -> Latin letters: Serbian / Macedonian letters by their official Latin forms (ћ = ć, not
    unidecode's Russian-style "tsh"), the rest by unidecode"""
    from unidecode import unidecode
    s = name.translate(SERBIAN) if re.search("[ђћљњџјЂЋЉЊЏЈѓќѕ]", name) else name
    return "".join(c if c.isascii() or unicodedata.category(c).startswith("L") and ord(c) < 0x250 else unidecode(c)
                   for c in s)


_NT = None


def _ukru_nt():
    global _NT
    if _NT is None:
        from . import ukru
        _NT = ukru.NameTest()
    return _NT


def rarity(name):
    """{folded token: number of distinct printed names in OpenAlex using it} (tokens used by < 10 names: 9)"""
    fr = swaps._freq()
    return {t: fr.get(t, swaps.ABSENT) for t in tokens(name)}
