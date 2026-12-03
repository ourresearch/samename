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


def _script(name):
    if han.HAN.search(name) and not re.search(r"[A-Za-z]", name):
        return "han"
    if CYR.search(name):
        return "cyrillic"
    if OTHER_SCRIPT.search(name):
        return "other"
    return "latin"


def _parts(name):
    """(words, initials) in Latin letters; words of 2+ letters, initials single letters ('W.H.' -> w, h)"""
    words, inits = han.latin_parts(name)
    return [w for w in words if len(w) >= 2] + [], inits + [w for w in words if len(w) == 1]


def _surname_rel(x, y):
    """relation of two surname words: 0 exact, 2 variant, 3 typo, None"""
    if x == y:
        return 0, "exact"
    ok, how = swaps.same_name(x, y)
    if ok:
        return 2, f"swaps:{how}"
    if xh.token_pair(x, y):
        return 2, "xh?"           # confirmed by the name-level x / h gate below
    if len(x) >= 4 and len(y) >= 4 and x[0] == y[0] and swaps._damerau1(x, y):
        return 3, "surname one edit (#1893)"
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
    if xh.token_pair(x, y):
        return 2, "xh?"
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
        if k not in out and (share is None or share >= SURNAME_MIN_SHARE):
            out.append(k)
    out = out or list(range(len(words)))
    if len(out) > 4:          # a whole byline printed as one name: comma head, first and last words only
        keep = [k for k in out if k in (0, len(words) - 1)] + [k for k in out[:2] if k not in (0, len(words) - 1)]
        out = keep[:4]
    return out


def _latin(a, b, hints_a, hints_b):
    wa, ia = _parts(a)
    wb, ib = _parts(b)
    if not wa or not wb:
        return Result("DIFFERENT", ["no surname word"])
    xh_level = xh.compare(a, b, hints_a, hints_b)
    best = None
    for i in _surname_candidates(a, wa):
        for j in _surname_candidates(b, wb):
            r, why = _surname_rel(wa[i], wb[j])
            if r is None or (why == "xh?" and xh_level != "VARIANT"):
                continue
            for A in _joins(wa[:i] + wa[i + 1:]):           # joined given parts (Min Biao / Minbiao), never the surname
                for B in _joins(wb[:j] + wb[j + 1:]):
                    cand = _align(A, ia, B, ib, r, why, xh_level)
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
            if r is not None and not (why == "xh?" and xh_level != "VARIANT"):
                pairs.append((r, x, y, why))
    pairs.sort()
    used_a, used_b = set(), set()
    for r, x, y, why in pairs:                       # strongest relations first, each word used once
        if x in used_a or y in used_b:
            continue
        used_a.add(x); used_b.add(y)
        worst = max(worst, r)
        if r >= 2:
            reasons.append(f"{x} / {y}: {'x / kh / h (origin signal)' if why == 'xh?' else why}")
    la, lb = [x for x in ga if x not in used_a], [y for y in gb if y not in used_b]
    ia, ib = list(ia), list(ib)
    partial = False
    for words, inits in ((la, ib), (lb, ia)):        # an initial explains a leftover word with that first letter
        for w in list(words):
            if w[0] in inits:
                inits.remove(w[0]); words.remove(w); partial = True
    common = collections.Counter(ia) & collections.Counter(ib)
    ia = list((collections.Counter(ia) - common).elements())
    ib = list((collections.Counter(ib) - common).elements())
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
        part = han.partial(h, l)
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
    return _latin(a, b, hints_a, hints_b)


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
