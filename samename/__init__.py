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
  DIFFERENT     no surname agreement, or generation marks that differ (Jr. / Sr., II / III, Filho / Neto; Nick, 16 Dec
                2026, #3593). A mark on one side only ('Iztok Fister Jr.' / 'Iztok Fister') is at most COMPATIBLE, reason
                'one name carries a generation mark the other lacks' (one person drops it often; father and son on one
                byline are the caller's to split). Marks: samename/generation.py
How likely each level is for one person vs two (likelihood ratios) is measured on OpenAlex pairs, not set here:
see the oxjob's calibration. Rarity (how many people share a name) is separate: rarity().
Zero LLM calls.
"""
import collections
import functools
import re
import unicodedata

from . import catalan, dialect, generation, han, swaps, xh
from .text import fold, tokens

FEATURES = {            # #2844 EXPLORE § 21: each switch validated on the ORCID gold set before it is turned on
    "particle_rule": True,      # a particle (de, da, van, di) only between other words of a 3+ word name
    "hyphen_unit": False,        # a hyphenated given name is one name: OFF (5 new misses: Flavia-Mirela / Flavia)
    "comma_strong": False,       # strong surname before a comma: OFF (5 new misses: Machado, Carolina Bezerra)
    "vowel_surname": True,      # surnames that differ by up to two vowels, consonants identical (Roustaei / Roostaee)
    "shortened_double": True,   # J. M. Leal Silva / Joana Silva: a left-over surname-like word is no given name
    "last_word_surname": True,  # without a comma, the last word is always tried as the surname
    "variant_initials": True,   # Y. for Julia (Yulia), Ye. / Yu. / Ju. two-letter initials
    "syllable_initials": True,  # Hanyang Liu / H. W. Liu: two initials against a two-syllable East Asian given name
    "given_tables": True,        # first-name variants from public tables (ORCID self-stated, JRC-Names, Wikidata, nicknames)
    "palladius": True,           # Chinese names in Cyrillic by the Palladius system (Ма Цзиньюй = Ma Jinyu)
    "fast_different": True,      # compare(): answer DIFFERENT at once when two Latin names share no gate key (_gate_keys)
    "short_forms": True,         # short forms of given names from Wiktionary (Des / Desmond, Nikos / Niko; #3501)
    "compound_part": True,       # first part of a compound given name printed alone (Jong / Jonghwa; Wikidata; #3501)
    "compound_korean": False,    # ... also any two Korean syllables (Unihan) beside a Korean surname: OFF (fresh Opus draw
                                 # 73 / 78 one name; Chi / Ching-Chieh read as Korean chi + eh)
    "caps_initials": True,       # #3502: 'Loftin, KA' / Keith A. Loftin: capitals in a mixed-case name re-read as initials when the first reading fails
    "dj": True,                  # đ / Đ also read as dj (ASCII Serbian: Djokovic) and gj (pre-1892 Croatian: Gjuro), not only d
    # oxjob #3500 (given-name spelling and romanization variants; EXPLORE § 4-6 there): chain and Greek validated
    # (gold +1 / 0 new wrong; fresh blind Opus 276 / 276 one name; co-author set: no two different names), Korean failed
    "chain_families": True,      # two romanization families in a row (Arcady / Arkadiy = spelling c/k + Cyrillic iy/y)
    "greek_romanization": True,  # both spellings of one Greek given name by ELOT 743 / ISO 843 / BGN/PCGN / ALA-LC (Emmanouel / Emmanouil)
    "korean_syllables": False,   # beside a Korean surname, syllable by syllable one Hangul syllable (Gyu / Kyu: RR / McCune-Reischauer)
    "name_flags": True,          # compare() sets Result.given_names_match and Result.surname_in_other_and_given_names_match (#3503); level unchanged
    "generation_marks": True,    # #3593: Jr. / Sr., II / III, Filho / Neto are different names (DIFFERENT); a mark on one side only caps the level at COMPATIBLE
    "sio_initials": False,       # #3503: let an initial stand for the first given name in surname_in_other_and_given_names_match
                                 # (S. K. Young / Sara Young-Baird): OFF, LR 40 vs 141 strict; what it adds is mostly hyphenated-surname typos
    # gaps found by #3490 on faculty-list names (#2844 EXPLORE § 26), each measured on its own:
    "given_typo": True,          # gap 1: one-letter typo in a long, rare given name (Phaneendra / Phaneedra) -> TYPO
    "truncated": True,           # gap 2: last letter cut from a hyphenated word (Wang Jian-pin, Cao Hai-ji / 曹海锦) -> COMPATIBLE
    "truncated_syllable": False, # gap 2: a Han given name's last syllable cut (卢振明 / Lu Zhen): OFF, Opus 0 of 50 one name
    "taiwan_latin": True,        # gap 3: Wade-Giles / Tongyong / passport spelling vs pinyin, both Latin (Chih-Wei Chang)
    "camel_caps": True,          # gap 4: camel-case pinyin with the surname in capitals glued on (WanGuoHOU)
    "connector_join": True,      # gap 5: three words glued over a connector (Anwar-ul-Haq / Anwarulhaq, Abd el Kader)
    "encoding_damage": True,     # gap 6: '?' or U+FFFD printed for a letter (Miros?aw, W?thrich) -> TYPO
    "japanese_given_first": True,  # #3973: a kanji / kana name printed with a space may be given name first (徹 田中 / T. Tanaka)
    "han_given_first": True,     # #3973: the same for Chinese and Korean names (伟 王 / W. Wang, 민수 김 / M. Kim)
    "surname_misreadings": True, # #3973: a Chinese surname is not read by another reading of its character (王 Wang, not Yu)
    # #3972: gaps found where samename is the first filter over all seat pairs (every rejected true pair read)
    "clean_marks": True,         # primes and spaced apostrophes (Jin′e, D' Antonio), UTF-8 read as Latin-1 (GÃ¼rlevik)
    "digraph_initials": True,    # Yu. V. / Y. V., K. Zh. / K. Z.; 'A.Yu.' read as A. + Yu.
    "han_variants": True,        # 髙橋 / 高橋, 斎藤 / 斉藤 / 齋藤, 王伟 / 王偉; kana names in the other order
    "consonant_initials": True,  # 'Enticott Jc': two consonants in title case are two initials
    "near": True,                # compare() sets Result.agreed and Result.near (samename/near.py); level unchanged
    "doubled_cjk": True,         # #4556: a Chinese, Japanese or Korean name printed twice (王伟 王伟) is read once
    "weak_short_forms": True,    # gap 7: clipped short forms Wiktionary glosses for the other gender too (Chris / Christina) -> TYPO
}

LEVELS = ["EXACT", "FOLD_EQUAL", "VARIANT", "TYPO", "COMPATIBLE", "SURNAME_ONLY", "CONFLICT", "DIFFERENT"]
RANK = {lv: i for i, lv in enumerate(LEVELS)}
_ResultBase = collections.namedtuple("Result", "level reasons")


class Result(_ResultBase):
    """(level, reasons), a two-field tuple as before (callers unpack it and compare it with ==). compare() also sets
    two extra outputs as attributes, on pairs it rejects (CONFLICT or DIFFERENT), read from the two printed names alone
    (oxjob #3503, Nick 15-16 Dec 2026: find people whose surname changed, e.g. at marriage). They are not part of the
    tuple, so unpacking, equality and the SQL function's fields are unchanged, and they never change the level:
      given_names_match                       the given names agree and no surname word of one relates to a surname
                                              word of the other (a replaced surname: Marcela Ševčíková / Marcela Janošková)
      surname_in_other_and_given_names_match  the given names agree and the surname of one name is in the other name,
                                              outside its first given name (a kept or added surname: Jessica G. Briggs /
                                              Jessica Briggs Baffoe-Djan; Camila Silveira Cavalheiro / Camila Cavalheiro Pezzin)
      notes                                   one line per flag that fired, saying which words
    How strong each flag is (likelihood ratios by given-name rarity) is measured in oxjob #3503, not set here."""
    given_names_match = False
    surname_in_other_and_given_names_match = False
    notes = ()
    agreed = None       # (kind, full, initials): how much of the names agrees (samename/near.py; #3972)
    near = None         # why a rejected pair could still be one person's bylines: typo, middle, extra, surname, han
    FLAGS = ("given_names_match", "surname_in_other_and_given_names_match")

    def __new__(cls, level, reasons, given_names_match=False, surname_in_other_and_given_names_match=False, notes=()):
        self = super().__new__(cls, level, reasons)
        if given_names_match or surname_in_other_and_given_names_match or notes:
            self.given_names_match = bool(given_names_match)
            self.surname_in_other_and_given_names_match = bool(surname_in_other_and_given_names_match)
            self.notes = tuple(notes)
        return self

    def __repr__(self):
        extra = "".join(f", {k}=True" for k in self.FLAGS if getattr(self, k))
        return f"Result(level={self.level!r}, reasons={self.reasons!r}{extra})"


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


def _ordered(name, whole=None):
    """the name's parts in printed order: [(token, is_initial)]"""
    out = []
    forced = han.caps_initial_tokens(whole or name) if han._FORCE_CAPS.get() else ()   # whole: the full name, for a part
    for raw in re.split(r"[\s,;]+", re.sub(r"(?<=\w)['’ʼ`´](?=\w)", "", han.repair(name))):
        raw = raw.strip("-")
        letters = re.sub(r"[^A-Za-z]", "", fold(raw))
        if not letters:
            continue
        if han._digraph_initial(raw):
            out.append((letters.lower(), True))
            continue
        if han._dotted_run(raw):
            out += [(re.sub("[^a-z]", "", fold(x)), True) for x in raw.split(".") if x.strip("-")]
            continue
        if ("." in raw and len(letters) <= 3) or len(letters) == 1 or han._caps_initials(raw, letters) or raw in forced:
            out += [(c, True) for c in letters.lower()]
        else:
            out += [(w, len(w) == 1) for w in re.split(r"[^a-z]+", fold(raw)) if w]
    return out


PARTICLES = {"de", "da", "do", "dos", "das", "del", "della", "di", "du", "van", "von", "der", "den", "ter", "la", "le",
             "el", "al", "y", "e", "i"}


EQUIV_INITIALS = [{"yu", "ju", "iu"}, {"ye", "je", "ie", "e"}, {"ya", "ja", "ia"}, {"yo", "jo", "io"}]


def _beside_surname(words, sp, side):
    """every word stands right next to that side's paired surname in the printed name, initials counted (Leal Silva,
    Marinho-Reis; not Mohammed A. Zabara)"""
    if not sp:
        return False
    last, sur, wl = sp[side]
    name = _NAMES.get()[side]
    toks = [t for t, i in _ordered(name)]
    if sur not in toks:
        return False
    k = toks.index(sur)
    return all(w in toks and abs(toks.index(w) - k) == 1 for w in words)


def _init_ok(init, word):
    """does an initial ('j', or two-letter 'yu') stand for this word? With variant_initials also through the word's
    known variants (Y. for Julia via Yulia) and the Cyrillic initial classes (Yu. / Ju. / Iu.; Ye. for Ekaterina)"""
    if word.startswith(init):
        return True
    if not FEATURES["variant_initials"]:
        return False
    for cls in EQUIV_INITIALS:
        if init in cls and any(word.startswith(c) for c in cls):
            return True
    return any(v.startswith(init) for v in _variant_forms(word))


_VF = None


def _variant_forms(word):
    """the word's variants from the given-name tables (#2597, Catalan, Ukrainian / Russian)"""
    global _VF
    if _VF is None:
        _VF = collections.defaultdict(set)
        for x, y in swaps._variants():
            _VF[x].add(y)
        for r in catalan._pairs().values():
            _VF[fold(r["catalan"])].add(fold(r["castilian"])); _VF[fold(r["castilian"])].add(fold(r["catalan"]))
    return _VF.get(swaps.fold_ext(word), ())


_SYL = None


def _syllable_sets():
    global _SYL
    if _SYL is None:
        import csv, os
        from .text import DATA
        py = set(open(os.path.join(DATA, "pinyin_syllables.txt")).read().split())
        ko = set()
        for r in csv.reader(open(os.path.join(DATA, "korean_spellings.tsv"), encoding="utf-8"), delimiter="\t"):
            if "\uac00" <= r[0] <= "\ud7a3":
                ko |= set(r[1].split())
        _SYL = (py, ko)
    return _SYL


KOREAN_SURNAMES = {"kim", "lee", "park", "choi", "jung", "jeong", "kang", "cho", "yoon", "jang", "lim", "han", "oh",
                   "seo", "shin", "kwon", "hwang", "ahn", "song", "jeon", "hong", "ko", "moon", "yang", "son", "bae",
                   "baek", "heo", "yoo", "nam", "shim", "noh", "ha", "kwak", "sung", "cha", "joo", "woo", "koo", "min",
                   "ryu", "na", "jin", "ji", "eom", "chae", "yi", "rhee", "pak", "choe", "chung", "yun", "chang", "im"}


def _syllables(w, surname=""):
    """two-syllable readings of a given name: pinyin when the surname is a Chinese surname spelling, Korean when it is a
    common Korean surname (Hanyang -> han + yang; Hyungdo -> hyung + do); every syllable has a vowel"""
    py, ko = _syllable_sets()
    sets = []
    if surname in dialect._surname_spellings():
        sets.append(py)
    if surname in KOREAN_SURNAMES:
        sets.append(ko)
    vow = lambda t: any(c in "aeiouy" for c in t)
    return [(w[:k], w[k:]) for k in range(2, len(w) - 1)
            if vow(w[:k]) and vow(w[k:]) and any(w[:k] in st and w[k:] in st for st in sets)]


def _take_two(inits, x, y):
    """remove two initials that start syllables x and y, in either order; True if found"""
    for a_, b_ in ((x, y), (y, x)):
        if a_[0] in inits:
            rest = list(inits); rest.remove(a_[0])
            if b_[0] in rest:
                inits.remove(a_[0]); inits.remove(b_[0])
                return True
    return False


_EA = None


def _east_asian(surname):
    """a Chinese surname spelling (any reading of a common surname character) or a common Korean surname"""
    global _EA
    if _EA is None:
        _EA = set(dialect._surname_spellings()) | {"kim", "lee", "park", "choi", "jung", "jeong", "kang", "cho", "yoon",
                                                    "jang", "lim", "han", "oh", "seo", "shin", "kwon", "hwang", "ahn",
                                                    "song", "jeon", "hong", "ko", "moon", "yang", "son", "bae", "baek",
                                                    "heo", "yoo", "nam", "shim", "noh", "ha", "kwak", "sung", "cha",
                                                    "joo", "woo", "koo", "min", "ryu", "na", "jin", "ji", "eom", "chae"}
    return surname in _EA


def _hyphen_groups(name):
    """the parts of each hyphenated word of a name, as sets (In-Kyung -> {in, kyung})"""
    out = []
    for m in re.findall(r"[^\s,;]+(?:-[^\s,;]+)+", han.repair(name)):
        parts = frozenset(t for t in (re.sub(r"[^a-z]", "", fold(x)) for x in m.split("-")) if t)
        if len(parts) >= 2:
            out.append(parts)
    return tuple(out)


def _particles(name):
    """the words of a name that act as particles: all of PARTICLES, or with particle_rule only those between other
    parts (initials count) of a 3+ part name (Diego da Silva, I. T. da Silva; not Di Wu, not Van Luc Nguyen)"""
    toks = [t for t, i in _ordered(name)]
    if not FEATURES["particle_rule"]:
        return {w for w in toks if w in PARTICLES}
    return {w for k, w in enumerate(toks) if w in PARTICLES and len(toks) >= 3 and 0 < k < len(toks) - 1}


def _first_given(name, surname):
    """the first given part in printed order: after the comma in "Family, Given", else the first part that is not the
    paired surname (or a piece of it when it was joined), a particle or an optional word"""
    tail = _ordered(name.split(",", 1)[1], name) if "," in name else None
    order = tail or _ordered(name)
    parts = _particles(name)
    for t, ini in order:
        if t == surname or (not ini and len(t) >= 2 and t in surname and len(surname) > len(t)) \
                or (not ini and (t in parts or t in OPTIONAL or t == "thi")):   # Vietnamese Thị marks the given name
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
        if (xi and _init_ok(x, y)) or (yi and _init_ok(y, x)) or (xi and yi and x == y):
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
_PART = contextvars.ContextVar("part", default=(frozenset(), frozenset()))   # particle words per side
_HYPH = contextvars.ContextVar("hyph", default=((), ()))              # hyphenated given-name groups per side
_NAMES = contextvars.ContextVar("names", default=("", ""))            # the two printed names being aligned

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


GIVEN_TABLE_MIN_ORCID = int(__import__("os").environ.get("SAMENAME_GIVEN_MIN", "2"))
_GT = None


def _given_table(x, y):
    """(orcid_n, jrc_n, p2597) if the two first names are listed together by a public source, else None
    (data/given_variants_public.tsv; work/given_tables/build_public_table.py in #2844)"""
    global _GT
    if _GT is None:
        import csv, os
        from .text import DATA
        _GT = {}
        for r in csv.DictReader(open(os.path.join(DATA, "given_variants_public.tsv"), encoding="utf-8"), delimiter="\t"):
            _GT[(r["a"], r["b"])] = (int(r["orcid_n"]), int(r["jrc_n"]), r["p2597"], int(r["coauthor_n"]), float(r["lift"]))
    a, b = sorted((swaps.fold_ext(x), swaps.fold_ext(y)))
    v = _GT.get((a, b))
    if not v:
        return None
    orcid_n, jrc_n, p2597, coauthor_n, lift = v
    if p2597 == "v1":
        return v
    if orcid_n >= GIVEN_TABLE_MIN_ORCID and lift >= 1.0:      # stated on 2+ ORCID records, more often than chance
        return v
    # JRC-Names alone lets in news-text junk (Mahmmoud / Mohammed, Deng / Ding, Koenig / Rey): it needs a second
    # source, one ORCID record or #2597's Wikidata / nickname candidates, and never two co-authors (Mario / María)
    if jrc_n >= 1 and coauthor_n == 0 and ((orcid_n >= 1 and lift >= 1.0) or p2597):
        return v
    return None


_SF = None
CYRILLIC_LANGS = {"Russian", "Ukrainian", "Bulgarian", "Belarusian", "Serbo-Croatian", "Macedonian"}


def _short_form(x, y):
    """(rel, lang, page) if Wiktionary glosses one first name as a short form of the other (data/given_short_forms.tsv,
    build/wiktionary_short_forms.py; #3501): Des / Desmond, Nikos / Niko (Greek vocative). Names romanized from
    Cyrillic are also keyed by their Cyrillic romanization family (Tetjana = Tetiana = Tetyana)."""
    global _SF
    if _SF is None:
        import csv, os
        from .text import DATA
        _SF = {}
        for r in csv.DictReader(open(os.path.join(DATA, "given_short_forms.tsv"), encoding="utf-8"), delimiter="\t"):
            v = (r["rel"], r["lang"], r["page"], r.get("both_genders") == "1")
            _SF[("w", r["short"], r["long"])] = v
            if r["lang"] in CYRILLIC_LANGS:
                _SF[("c", swaps.family_key(r["short"], "cyrillic"), swaps.family_key(r["long"], "cyrillic"))] = v
    a, b = swaps.fold_ext(x), swaps.fold_ext(y)
    for s_, l_ in ((a, b), (b, a)):
        v = _SF.get(("w", s_, l_)) or _SF.get(("c", swaps.family_key(s_, "cyrillic"), swaps.family_key(l_, "cyrillic")))
        if v:
            return v
    return None


_COMP = None
COMP_STOP = {"et", "al", "de", "da", "do", "di", "du", "la", "le", "el", "md", "dr", "jr", "sr", "bin", "van", "von",
             "der", "den", "del", "dos", "das", "abd", "abu", "ibn", "ul", "ur", "mc", "mac", "st"}


def _compound_part(x, y):
    """the longer word is a compound given name whose first part is the shorter word, by Wikidata: a given-name item
    with "has part(s)" (P527) naming the part (Jong-hwa = Jong + Hwa, Chan-hee, Annemarie, Mohammadreza;
    data/given_compounds.tsv, build/wikidata_compound_given.py; #3501). Then 'part of a compound given name',
    COMPATIBLE like an initial (Jong fits Jonghwa and Jongmin). Not beside a Chinese surname: one-syllable Chinese
    given names are names of their own (Wei / Weiming)."""
    global _COMP
    s_, l_ = sorted((x, y), key=len)
    if len(s_) < 2 or not l_.startswith(s_) or s_ in COMP_STOP:
        return None
    if _COMP is None:
        import csv, os
        from .text import DATA
        _COMP = {}
        for r in csv.DictReader(open(os.path.join(DATA, "given_compounds.tsv"), encoding="utf-8"), delimiter="\t"):
            _COMP[(r["compound"], r["first"])] = r["item"]
    sp = _SURPOS.get()
    surs = {sp[0][1], sp[1][1]} if sp else set()
    item = _COMP.get((l_, s_))
    if not item and FEATURES["compound_korean"] and surs & KOREAN_SURNAMES and l_ not in _syllable_sets()[0] \
            and any(a == s_ for a, b in _syllables(l_, next(iter(surs & KOREAN_SURNAMES)))):
        item = "Unihan Korean syllables"                # Jongkyu = jong + kyu beside a Korean surname
    if not item or l_ in _syllable_sets()[1]:          # Hyeon is one Korean syllable, not Hye + on
        return None
    printed = _PRINTED.get()
    if printed and (l_ not in printed or s_ not in printed):     # not a join samename made: Juan Carlos / Juan
        return None
    if (swaps.surname_share(l_) or 0) >= 0.5:          # the long word is mostly a surname
        return None
    if surs & set(dialect._surname_spellings()) and not surs & KOREAN_SURNAMES:
        return None
    src = item if item.startswith("Unihan") else f"Wikidata {item}"
    return f"part of a compound given name ({s_} + {l_[len(s_):]}, {src})"


_GREEK = None


def _greek(x, y):
    """the Greek given name both words spell by the published romanization systems (data/greek_romanizations.tsv,
    build/greek_romanization.py: Wikipedia "Romanization of Greek" tables x Wikidata Greek given names), or None;
    4+ letters each"""
    global _GREEK
    if _GREEK is None:
        import csv, os
        from .text import DATA
        _GREEK = collections.defaultdict(set)
        for r in csv.DictReader(open(os.path.join(DATA, "greek_romanizations.tsv"), encoding="utf-8"), delimiter="\t"):
            _GREEK[r["latin"]].add(r["greek"])
    a, b = swaps.fold_ext(x), swaps.fold_ext(y)
    if a == b or min(len(a), len(b)) < 4:
        return None
    common = _GREEK.get(a, set()) & _GREEK.get(b, set())
    return min(common) if common else None


_KO_SP = None


def _ko_segs(w, depth=0):
    """readings of a Latin word as 1-3 romanized Korean syllables (data/korean_spellings.tsv, from Unihan)"""
    if not w:
        return [[]]
    if depth == 3:
        return []
    out = []
    for k in range(1, min(7, len(w)) + 1):
        if w[:k] in _KO_SP:
            out += [[w[:k]] + rest for rest in _ko_segs(w[k:], depth + 1)]
    return out


def _korean_latin(x, y):
    """beside a common Korean surname: the two given words read as the same Hangul syllables, syllable by syllable,
    with the fewest syllables each word allows (Seong is one syllable, never se + ong); returns the Hangul or None"""
    global _KO_SP
    sp = _SURPOS.get()
    if not sp or not (sp[0][1] in KOREAN_SURNAMES or sp[1][1] in KOREAN_SURNAMES):
        return None
    if _KO_SP is None:
        import csv, os
        from .text import DATA
        _KO_SP = collections.defaultdict(set)
        for r in csv.reader(open(os.path.join(DATA, "korean_spellings.tsv"), encoding="utf-8"), delimiter="\t"):
            if "\uac00" <= r[0] <= "\ud7a3":
                for t in r[1].split():
                    _KO_SP[t].add(r[0])
    a, b = swaps.fold_ext(x), swaps.fold_ext(y)
    if a == b:
        return None
    pa, pb = _ko_segs(a), _ko_segs(b)
    if not pa or not pb:
        return None
    na, nb = min(map(len, pa)), min(map(len, pb))
    if na != nb:
        return None
    for p in (p for p in pa if len(p) == na):
        for q in (q for q in pb if len(q) == nb):
            if all(_KO_SP[u] & _KO_SP[v] for u, v in zip(p, q)):
                return "".join(min(_KO_SP[u] & _KO_SP[v]) for u, v in zip(p, q))
    return None


def _hg(x, y):
    """Ukrainian г is h in Ukrainian romanization, g in Russian-style (Horbachova / Gorbachova, Hennadiy / Gennadiy):
    equal once h and g are one letter, 4+ letters; used only with the Cyrillic-origin gate of samename.xh"""
    return x != y and len(x) == len(y) >= 4 and x.replace("h", "g") == y.replace("h", "g") and not swaps.both_pinyin(x, y)


VOWELS_Y = set("aeiouy")


def _vowels_only(x, y):
    """the same consonants in the same order, and at most two vowel edits (Roustaei / Roostaee, Neupane / Nyaupane)"""
    if [c for c in x if c not in VOWELS_Y] != [c for c in y if c not in VOWELS_Y]:
        return False
    prev = list(range(len(y) + 1))
    for i, cx in enumerate(x, 1):
        cur = [i]
        for j, cy in enumerate(y, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (cx != cy)))
        prev = cur
    return prev[-1] <= 2


def _surname_rel(x, y):
    """relation of two surname words: 0 exact, 2 variant, 3 typo, None.
    EVERY RULE HERE NEEDS A KEY IN _word_keys (the fast DIFFERENT gate); tests/test_fast_different.py checks it."""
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
    if FEATURES["vowel_surname"] and min(len(x), len(y)) >= 4 and _vowels_only(x, y) and not swaps.both_pinyin(x, y):
        return 3, "surname vowels differ (up to two, consonants equal)"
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
    if FEATURES["given_tables"] and (v := _given_table(x, y)):
        return 2, f"first-name variant (public tables: ORCID {v[0]} (lift {v[4]:.3g}), JRC {v[1]}{', #2597 ' + v[2] if v[2] else ''})"
    if FEATURES["short_forms"] and (v := _short_form(x, y)):
        if not v[3]:
            return 2, f"short form (Wiktionary {v[1]} {v[2]}, {v[0]})"
        if FEATURES["weak_short_forms"] and min(len(x), len(y)) >= 4:     # Chris / Christina; not Ada / Adam, Sam
            return 3, f"clipped short form, also a name of the other gender (Wiktionary {v[1]} {v[2]})"
    if FEATURES["compound_part"] and (why := _compound_part(x, y)):
        return 2, why
    if FEATURES["greek_romanization"] and (g := _greek(x, y)):
        return 2, f"one Greek name, two romanizations ({g}; ELOT 743 / ISO 843 / BGN/PCGN / ALA-LC)"
    if FEATURES["korean_syllables"] and (k := _korean_latin(x, y)):
        return 2, f"one Korean name, two romanizations ({k})"
    if FEATURES["chain_families"] and (c := swaps.same_name_chain(x, y)):
        return 2, f"swaps:{c}"
    if xh.token_pair(x, y):
        return 2, "xh?"
    if _hg(x, y):
        return 2, "hg?"
    if swaps.likely_typo(x, y):
        return 3, "typo by frequency (#2597)"
    if FEATURES["given_typo"] and _long_given_typo(x, y):
        return 3, "given-name typo (one letter inside a long, rare name)"
    return None, ""


GIVEN_TYPO_MIN_LEN = 8          # both spellings this long or longer (7 joined Brijesh / Brajesh, Gurseen / Gurmeen)
GIVEN_TYPO_MAX_RARE = 1000      # the rarer spelling printed in at most this many names (two common names are two names)


def _long_given_typo(x, y):
    """#3490 gap 1: Phaneendra / Phaneedra, Govindsamy / Govindswamy, Ayiguzali / Ayiguzhali. One Damerau edit, both 8+
    letters, same first letter and same last two letters (an edit at the end makes another name: Christian /
    Christina, Daniela / Daniele), both words as printed (not glued by _joins: Francesca de / Francesco de), not two
    pinyin words (Xiangyang / Xiangrong stay apart) nor two Korean two-syllable names (Sangwoo / Sungwoo), and the
    rarer spelling used in at most GIVEN_TYPO_MAX_RARE printed names (Michele / Michelle are two common names)"""
    printed = _PRINTED.get()
    if printed and (x not in printed or y not in printed):     # not words glued here: Francesca de / Francesco de
        return False
    fx, fy = swaps.fold_ext(x), swaps.fold_ext(y)
    if min(len(fx), len(fy)) < GIVEN_TYPO_MIN_LEN or fx[0] != fy[0] or fx[-2:] != fy[-2:] or swaps.both_pinyin(x, y):
        return False
    if not swaps._damerau1(fx, fy):
        return False
    ko = _syllable_sets()[1]
    if any(fx[:k] in ko and fx[k:] in ko for k in range(1, len(fx))) and \
            any(fy[:k] in ko and fy[k:] in ko for k in range(1, len(fy))):
        return False                                   # two Korean syllable pairs: Sangwoo / Sungwoo are two names
    fr = swaps._freq()
    return min(fr.get(fx, swaps.ABSENT), fr.get(fy, swaps.ABSENT)) <= GIVEN_TYPO_MAX_RARE


CONNECTORS = {"ul", "ud", "ur", "us", "uz", "un", "al", "el", "ad", "ed", "ar", "as", "an", "at", "az", "ush", "ibn"}
# Arabic-origin compounds print a connector (the article al / el / ul and its assimilated forms) between two words:
# Anwar-ul-Haq = Anwarulhaq, Abd el Kader = Abdelkader, Nur ud Din = Nuruddin (#3490 gap 5)


def _joins(words):
    """the word list plus versions with two adjacent words joined (Min Biao / Minbiao); none for long names"""
    out = [words]
    if len(words) > 6:
        return out
    for i in range(len(words) - 1):
        out.append(words[:i] + [words[i] + words[i + 1]] + words[i + 2:])
    if FEATURES["connector_join"]:
        for i in range(len(words) - 2):
            if words[i + 1] in CONNECTORS:
                out.append(words[:i] + [words[i] + words[i + 1] + words[i + 2]] + words[i + 3:])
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
        if FEATURES["comma_strong"] and any((swaps.surname_share(words[k]) or 0) >= 0.5 for k in out):
            return out                                # "Du, Li": a strong surname before the comma is the surname
    elif FEATURES["last_word_surname"] and words:
        out = [len(words) - 1]                        # the last word is always a candidate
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
    _PART.set((frozenset(_particles(a)), frozenset(_particles(b))))
    _HYPH.set((_hyphen_groups(a), _hyphen_groups(b)))
    _NAMES.set((a, b))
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
    comp = []                                        # (side printing the short part, the rest of the compound)
    for r, x, y, why in pairs:                       # strongest relations first, each word (by position) used once
        ix = next((k for k, w in enumerate(ga) if w == x and k not in used_a), None)
        iy = next((k for k, w in enumerate(gb) if w == y and k not in used_b), None)
        if ix is None or iy is None:
            continue
        used_a.add(ix); used_b.add(iy)
        if why.startswith("part of a compound"):
            comp.append((0 if len(x) < len(y) else 1, max(x, y, key=len)[min(len(x), len(y)):]))
        worst = max(worst, r)
        if r >= 2:
            reasons.append(f"{x} / {y}: " + {"xh?": "x / kh / h (origin signal)", "hg?": "Ukrainian h / g (origin signal)"}.get(why, why))
    pa_, pb_ = _PART.get()
    la = [w for k, w in enumerate(ga) if k not in used_a and w not in pa_]   # a left-over "da" / "van" is no name
    lb = [w for k, w in enumerate(gb) if k not in used_b and w not in pb_]
    paired_a = {ga[k] for k in used_a}
    paired_b = {gb[k] for k in used_b}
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
    partial = bool(comp)
    for side, rest in comp:    # the side printing only the first part may add an initial for the rest, nothing else
        words, inits = (la, ia) if side == 0 else (lb, ib)
        if words:                                    # Young-Min / Youngman: 'min' is not 'man'
            return Result("CONFLICT", reasons + [f"compound given name: the rest '{rest}' does not fit {words}"])
        if inits:
            if rest[0] not in inits:                 # Eun A. / Eunjin: A. is not jin
                return Result("CONFLICT", reasons + [f"compound given name: the rest '{rest}' does not fit {inits}"])
            inits.remove(rest[0])
    printed = _PRINTED.get()
    by_initial = set()
    sp0 = _SURPOS.get()
    for side, (words, inits) in enumerate(((la, ib), (lb, ia))):   # an initial explains a leftover word
        for w in list(words):
            if printed and w not in printed:                           # not a glued word: Jeong Wook / J. S.
                continue
            own = (ia, ib)[side]                                    # this side's own initials (B.C. / Byeong C.)
            extra = list((collections.Counter(inits) - collections.Counter(own)).elements())
            if FEATURES["syllable_initials"] and len(extra) > len(words) and sp0 and _east_asian(sp0[side][1]):
                splits = _syllables(w, sp0[side][1])
                if splits:
                    hit = next(((x, y) for x, y in splits if _take_two(inits, x, y)), None)
                    if hit:
                        words.remove(w); partial = True; by_initial.add(w)
                    continue                                           # Hanyang / H. W.: no single-initial reading
            i = next((i for i in inits if _init_ok(i, w)), None)
            if i is not None:
                inits.remove(i); words.remove(w); partial = True; by_initial.add(w)
    if FEATURES["digraph_initials"]:                               # Yu. V. / Y. V.: one initial, two printings
        for x in [i for i in ia if i not in ib]:
            y = next((j for j in ib if j not in ia and (min(len(x), len(j)) == 1 and x[0] == j[0]
                                                        or any(x in c and j in c for c in EQUIV_INITIALS))), None)
            if y is not None:
                ia[ia.index(x)] = y; partial = True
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
    if FEATURES["hyphen_unit"] and sp and _east_asian(sp[0][1]):   # In-Kyung is one name (East Asian names only:
        ha, hb = _HYPH.get()                                            # Flavia-Mirela is often printed Flavia)
        for left, groups, paired in ((la, ha, paired_a), (lb, hb, paired_b)):
            for g in groups:
                if g & paired and g & set(left):
                    return Result("CONFLICT", reasons + [f"part of a hyphenated given name left over: {sorted(g & set(left))}"])
    # a full given name explained only by an initial, while the other side spells a different full given name:
    # Dorothy Bishop / D. Tim Bishop, John Smith / J. Robert Smith
    other_left = lb if set(by_initial) & set(ga) else la
    if by_initial and ((set(by_initial) & set(ga) and lb and not la) or (set(by_initial) & set(gb) and la and not lb)) \
            and not used_a and not (FEATURES["shortened_double"] and other_left
                                    and all((swaps.surname_share(w) or 0) >= 0.3 for w in other_left)
                                    and _beside_surname(other_left, sp, 1 if set(by_initial) & set(ga) else 0)):
        return Result("CONFLICT", reasons + [f"the full given names differ ({sorted(by_initial)} / {la or lb})"])
    if (la or ia) and (lb or ib):
        return Result("CONFLICT", reasons + [f"given parts that do not pair: {la + ia} / {lb + ib}"])
    if la or lb or ia or ib or partial:
        return Result("COMPATIBLE", reasons + ["initials or a missing part"])
    return Result(["FOLD_EQUAL", "FOLD_EQUAL", "VARIANT", "TYPO"][worst], reasons)


@functools.lru_cache(maxsize=1 << 12)       # about 2 KB an entry, filled in every process: kept small (#3973)
def _word_keys(w):
    """keys that two words share whenever _surname_rel(x, y) can relate them (a necessary condition, never
    sufficient): the word, its folds, one key per romanization family (swaps.same_name), the x / kh / h key, h = g,
    the one-deletion neighbourhood (Damerau one edit, 4+ letters), the consonant skeleton (vowels only), Lü."""
    ks = {("w", w), ("fx", swaps.fold_ext(w)), ("xh", xh.key(w))}
    ks.update(("fam", fam, swaps.family_key(w, fam)) for fam in swaps.rules())
    if w in LU:
        ks.add(("lu",))
    if len(w) >= 4:
        ks.add(("hg", w.replace("h", "g")))
        ks.add(("d1", w))
        ks.update(("d1", w[:i] + w[i + 1:]) for i in range(len(w)))
        ks.add(("cons", "".join(c for c in w if c not in VOWELS_Y)))
    return frozenset(ks)


@functools.lru_cache(maxsize=1 << 12)       # about 2 KB an entry, filled in every process: kept small (#3973)
def _gate_keys(name):
    """every key a word of this Latin name (and every join of two adjacent words, as _latin_try reads them) can share
    with another name's words; None when the fast gate must not answer (đ / gj readings, a parenthesis, no words)"""
    if re.search("[đĐðÐ(]", name):
        return None
    words = _parts(name)[0]
    toks = tokens(name)
    if not words or not toks:
        return None
    every = set(words) | set(toks) | {words[i] + words[i + 1] for i in range(len(words) - 1)}
    if FEATURES["connector_join"]:
        every |= {words[i] + words[i + 1] + words[i + 2] for i in range(len(words) - 2) if words[i + 1] in CONNECTORS}
    out = set()
    for w in every:
        out |= _word_keys(w)
    return frozenset(out)


def _compare(a, b, hints_a=None, hints_b=None):
    """compare()'s level and reasons: the main reading (_compare_core), then, when it does not accept, the #3490 rescues
    (encoding damage, Taiwanese spellings, truncated names)"""
    a, b = unicodedata.normalize("NFC", a or "").strip(), unicodedata.normalize("NFC", b or "").strip()
    if not a or not b:
        return Result("DIFFERENT", ["empty"])
    if a == b:
        return Result("EXACT", [])
    r = _compare_core(a, b, hints_a, hints_b)
    if RANK[r.level] <= RANK["COMPATIBLE"]:
        return r
    sa, sb = _script(a), _script(b)
    for rescue in (_rescue_given_first, _rescue_damage, _rescue_taiwan, _rescue_truncated):
        r2 = rescue(a, b, sa, sb, hints_a, hints_b)
        if r2 is not None and RANK[r2.level] < RANK[r.level]:
            r = r2
            if RANK[r.level] <= RANK["COMPATIBLE"]:
                break
    return r


def _rescue_given_first(a, b, sa, sb, hints_a, hints_b):
    """#3973: a Chinese or Korean name printed given name first (伟 王, 민수 김) against a Latin name"""
    if not FEATURES["han_given_first"] or "latin" not in (sa, sb) or not {sa, sb} & {"han", "hangul"}:
        return None
    h, l = (a, b) if sb == "latin" else (b, a)
    turned = han.given_first(h)
    if not turned:
        return None
    lv = han.swapped_level(turned, l, ("korean",) if "hangul" in (sa, sb) else han.SYSTEMS + ("korean",))
    return Result(lv, [f"name printed given name first ({turned})", {
        "VARIANT": "characters spell the Latin name", "COMPATIBLE": "given name as initials", "SURNAME_ONLY": "given name absent",
        "CONFLICT": "given name does not fit"}[lv]]) if lv else None


DAMAGE = re.compile("[?\ufffd]")       # '?' or the Unicode replacement character printed for a letter


def _rescue_damage(a, b, sa, sb, hints_a, hints_b):
    """#3490 gap 6: a letter lost to an encoding error ('Miros?aw', 'W\ufffdthrich'): each damaged word is read as a word
    of the other name with the same letters around one unknown letter; then the names are compared again, TYPO at best"""
    if not FEATURES["encoding_damage"]:
        return None
    for x, y, flip in ((a, b, False), (b, a, True)):
        if not re.search(r"\w[?\ufffd]|[?\ufffd]\w", x) or DAMAGE.search(y):
            continue
        ywords = [w for w in re.split(r"[\s,;\-.]+", y) if w]
        fixed, seen = x, []
        for t in set(re.findall(r"[^\s,;\-]*[?\ufffd][^\s,;\-]*", x)):
            core = t.strip(".")
            pat = "".join("." if DAMAGE.match(c) else re.escape(fold(c)) for c in core)
            hit = next((w for w in ywords if len(w) == len(core) and re.fullmatch(pat, fold(w))), None)
            if hit:
                fixed = fixed.replace(core, hit); seen.append(f"{core} = {hit}")
        if not seen:
            continue
        r = _compare_core(*((y, fixed) if flip else (fixed, y)), hints_a, hints_b)
        if RANK[r.level] <= RANK["COMPATIBLE"]:
            lv = r.level if RANK[r.level] >= RANK["TYPO"] else "TYPO"
            return Result(lv, r.reasons + [f"a letter lost to encoding damage ({'; '.join(seen)})"])
    return None


def _rescue_taiwan(a, b, sa, sb, hints_a, hints_b):
    """#3490 gap 3: one Latin name in pinyin, the other in Wade-Giles / Tongyong / passport spellings ('Zhang Zhiwei' /
    'Chih-Wei Chang'): the second is read as every pinyin name it can stand for (samename.taiwan); VARIANT when a reading
    pairs every part (a reading that only fits with a part left out or as a typo is not taken: Ming-Ta Lee / Ming-An Lee)"""
    if not FEATURES["taiwan_latin"] or sa != "latin" or sb != "latin":
        return None
    from . import taiwan
    best = None
    for x, y in ((a, b), (b, a)):
        wx, ix = han.latin_parts(x)
        wy, iy = han.latin_parts(y)
        if not taiwan.pinyin_shaped(wy):
            continue
        for reading in taiwan.readings(wx, ix):
            name = " ".join(reading + [i.upper() + "." for i in ix])
            r = _latin(name, y, hints_a, hints_b)
            if RANK[r.level] <= RANK["VARIANT"] and (best is None or RANK[r.level] < RANK[best.level]):
                best = Result("VARIANT",
                              r.reasons + [f"Taiwanese / Wade-Giles spelling read as pinyin ({name})"])
    return best


HYPHEN_END = re.compile(r"[^\W\d_]-[^\W\d_]{2,}\W*$")   # the printed name ends in the second part of a hyphenated word


def _rescue_truncated(a, b, sa, sb, hints_a, hints_b):
    """#3490 gap 2: a source cut the name short. Only when the cut name ends in a hyphenated word ('Cao Hai-ji', 'Wang
    Jian-pin'): without that shape a lost last letter cannot be told from two names (Wang Jin / Wang Jing, Zhao Hu / Zhao
    Hua are co-authors; #2844 EXPLORE § 26). Latin vs Latin: the cut name, letters run together, is the other (in printed
    order or with its first or last word moved to the other end) minus its last letter, 6+ letters left. Han vs Latin:
    the Latin name spells the Han name once a last letter is put back ('Cao Hai-ji' / 曹海锦). truncated_syllable: the
    Latin name spells the Han name without its given name's last character, given name printed last ('Lu Zhen' /
    卢振明). COMPATIBLE: one side has less."""
    if sa == sb == "latin" and FEATURES["truncated"]:
        for x, y in ((a, b), (b, a)):
            yt, xt = tokens(y), tokens(x)
            Y = "".join(yt)
            if len(Y) < 6 or len(xt) < 2 or not HYPHEN_END.search(y):
                continue
            for order in (xt, xt[1:] + xt[:1], xt[-1:] + xt[:-1]):
                if len(order[-1]) >= 2 and "".join(order)[:-1] == Y:
                    return Result("COMPATIBLE", [f"'{y}' is '{x}' with its last letter cut (a source that truncates names)"])
        return None
    if {sa, sb} == {"han", "latin"} and (FEATURES["truncated"] or FEATURES["truncated_syllable"]):
        h, l = (a, b) if sa == "han" else (b, a)
        lt = tokens(l)
        if len(lt) < 2 or han.latin_parts(l)[1]:
            return None
        if FEATURES["truncated"] and len("".join(lt)) >= 5 and HYPHEN_END.search(l):
            for c in "abcdefghijklmnopqrstuvwxyz":
                f = han.fits(h, l + c)
                if "pinyin" in f or "taiwan" in f:
                    return Result("COMPATIBLE", [f"Han characters read in {'pinyin' if 'pinyin' in f else 'taiwan'} once "
                                                 f"a cut last letter is put back ('{l}' + '{c}')"])
        if FEATURES["truncated_syllable"]:
            chars = han.HAN.findall(h)
            if len(chars) == 3 and lt and any(han._spell(chars[:1], lt[0], s) for s in ("pinyin", "taiwan")):
                f = han.fits("".join(chars[:2]), l)
                if f.get("pinyin") == "full" or f.get("taiwan") == "full":
                    return Result("COMPATIBLE", [f"Latin name spells {''.join(chars[:2])}: the given name's last character "
                                                 "cut (surname printed first)"])
    return None


def _once(name):
    """#4556: '王伟 王伟', '김민수, 김민수' -> the name once. Only when every part is the same Chinese, Japanese or Korean
    word of 2+ characters: '李 李' may be a surname and a given name"""
    if not FEATURES["doubled_cjk"]:
        return name
    w = [x for x in re.split(r"[\s,;、・，;]+", name) if re.search(r"\w", x)]
    if len(w) >= 2 and len(w[0]) >= 2 and len(set(w)) == 1 \
            and re.fullmatch("[\u3005\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff\uac00-\ud7a3]+", w[0]):
        return w[0]
    return name


def _compare_core(a, b, hints_a=None, hints_b=None):
    a1, b1 = _once(a), _once(b)
    if (a1, b1) != (a, b):
        if a1 == b1:
            return Result("FOLD_EQUAL", ["a name printed once and twice"])
        a, b = a1, b1
    sa, sb = _script(a), _script(b)
    if sa == sb == "latin" and FEATURES["fast_different"] and not hints_a and not hints_b:
        ka, kb = _gate_keys(a), _gate_keys(b)
        if ka is not None and kb is not None and ka.isdisjoint(kb):
            return Result("DIFFERENT", ["surnames do not agree"])      # what the full Latin path answers here
    if sa == "han" and sb == "han":
        ca, cb = han.HAN.findall(a), han.HAN.findall(b)
        if FEATURES["han_variants"]:
            a, b = han.unify(a), han.unify(b)
            if ca != cb and han.HAN.findall(a) == han.HAN.findall(b):
                return Result("FOLD_EQUAL", ["the same characters in another form (simplified, old or variant)"])
            ca, cb = han.HAN.findall(a), han.HAN.findall(b)
        if ca == cb or (sorted(ca) == sorted(cb) and len(re.split(r"[\s,]+", b.strip())) > 1
                        or sorted(ca) == sorted(cb) and len(re.split(r"[\s,]+", a.strip())) > 1):
            return Result("FOLD_EQUAL", ["same characters" + ("" if ca == cb else ", parts in the other order")])
        return Result("CONFLICT" if ca[:1] == cb[:1] else "DIFFERENT", ["Han names differ"])
    if {sa, sb} == {"han", "kana"} or (sa == sb == "kana"):
        from . import japanese
        if FEATURES["han_variants"]:
            pa, pb = ([w for w in re.split(r"[\s,、・]+", han.unify(x)) if w] for x in (a, b))
            if sorted(pa) == sorted(pb) or "".join(pa) == "".join(pb):
                return Result("FOLD_EQUAL", ["same characters, order or spacing"])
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
        if FEATURES["palladius"] and {sa, sb} == {"cyrillic", "latin"}:
            from . import palladius
            cyr, lat = (a, b) if sa == "cyrillic" else (b, a)
            if all(swaps.is_pinyin(t) for t in tokens(lat) if len(t) > 1):     # a pinyin-shaped Latin name only
                best = None
                for py in palladius.readings(cyr):
                    r = _latin(py, lat, None, None)
                    if best is None or RANK[r.level] < RANK[best.level]:
                        best = r
                if best and RANK[best.level] <= RANK["COMPATIBLE"]:
                    lv = "VARIANT" if RANK[best.level] <= RANK["VARIANT"] else best.level
                    return Result(lv, best.reasons + ["Cyrillic read as pinyin (Palladius system)"])
    if sa != "latin" or sb != "latin":
        a2 = _to_latin(a) if sa != "latin" else a
        b2 = _to_latin(b) if sb != "latin" else b
        if any(sorted(tokens(x)) == sorted(tokens(y)) for x in _dj_forms(a2) for y in _dj_forms(b2)):
            return Result("FOLD_EQUAL", ["transliterated; same parts"])
        if len(set(tokens(a2))) == 1 and set(tokens(a2)) == set(tokens(b2)):       # Иванов / Иванов Иванов
            return Result("COMPATIBLE", ["a single name printed once and twice", "transliterated"])
        r = _latin_dj(a2, b2, hints_a, hints_b)
        return Result(r.level if RANK[r.level] >= RANK["VARIANT"] else "VARIANT", r.reasons + ["transliterated"])
    if sorted(tokens(a)) == sorted(tokens(b)):
        return Result("FOLD_EQUAL", ["case, accents, punctuation or order"])
    if any(sorted(tokens(x)) == sorted(tokens(y)) for x in _dj_forms(a) for y in _dj_forms(b)):
        return Result("FOLD_EQUAL", ["case, accents, punctuation or order (đ written dj / gj)"])
    if len(set(tokens(a))) == 1 and set(tokens(a)) == set(tokens(b)):
        return Result("COMPATIBLE", ["a single name printed once and twice (Humaizi / Humaizi Humaizi)"])   # Nick, 2 Jan 2027 (#4556): 'Li Li' can be surname + given
    best = _latin_dj(a, b, hints_a, hints_b)
    if "(" in a or "(" in b:                          # Havlíková (Linhartová): the other surname, maiden or married
        for a2 in _paren_forms(a):
            for b2 in _paren_forms(b):
                r = _latin(a2, b2, hints_a, hints_b)
                if RANK[r.level] < RANK[best.level]:
                    best = Result(r.level, r.reasons + ["name in parentheses used"])
    if FEATURES["caps_initials"] and RANK[best.level] > RANK["COMPATIBLE"]:
        best = _caps_retry(a, b, hints_a, hints_b, best)
    return best


def _caps_retry(a, b, hints_a, hints_b, best):
    """#3502: read 2-3 capitals in a mixed-case name as glued initials ('Loftin, KA' = K. A. Loftin, 'ME Cissé'), only
    when the first reading gives worse than COMPATIBLE, and keep the second reading only if it reaches COMPATIBLE"""
    toks = han.caps_initial_tokens(a) | han.caps_initial_tokens(b)
    if not toks:
        return best
    tok = han._FORCE_CAPS.set(True)
    try:
        ia, ib = han.latin_parts(a)[1], han.latin_parts(b)[1]
        if len(ia) >= 2 and sorted(ia) == sorted(ib) and ia != ib:     # AM Barros / MA Barros: two people (co-authors)
            return best
        r = _latin_dj(a, b, hints_a, hints_b)
    finally:
        han._FORCE_CAPS.reset(tok)
    if RANK[r.level] <= RANK["COMPATIBLE"]:
        return Result(r.level, r.reasons + [f"capitals read as initials ({', '.join(sorted(toks))})"])
    return best


def _dj_forms(name):
    """the name, plus (when it prints đ / Đ) the same name with đ as dj and as gj. Serbian / Croatian đ is folded to d,
    but without diacritics it is usually written dj ("ASCII Serbian": Đoković = Djokovic), and some personal names keep
    the digraph gj used before đ was adopted (Gjuro, Gjalski). Source: English Wikipedia, "Gaj's Latin alphabet",
    revision 1385959640 (16 Nov 2026), sections on Serbian names and ASCII Serbian; oxjob #2844 EXPLORE § 24."""
    if not FEATURES["dj"] or not re.search("[đĐðÐ]", name):          # Ð (U+00D0, eth) is often printed for Đ (U+0110)
        return [name]
    t = name.replace("Ð", "Đ").replace("ð", "đ")
    return [name, t.replace("đ", "dj").replace("Đ", "Dj"), t.replace("đ", "gj").replace("Đ", "Gj")]


def _latin_dj(a, b, hints_a, hints_b):
    """_latin, also trying the dj / gj readings of đ on either side (_dj_forms)"""
    best = _latin(a, b, hints_a, hints_b)
    for a2 in _dj_forms(a):
        for b2 in _dj_forms(b):
            if (a2, b2) != (a, b) and RANK[best.level] > RANK["FOLD_EQUAL"]:
                r = _latin(a2, b2, hints_a, hints_b)
                if RANK[r.level] < RANK[best.level]:
                    best = Result(r.level, r.reasons + ["đ read as dj / gj"])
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


# ---- oxjob #3503: two extra outputs, read from the printed names alone -------------------------------------------------

DEGREES = ["md", "m\\.d", "phd", "ph\\.d", "mbbs", "fcps", "frcs", "frcp", "msc", "bsc", "mph", "dds", "dmd", "mba"]
VIET_SURNAMES = {"nguyen", "tran", "le", "pham", "hoang", "huynh", "phan", "vu", "vo", "dang", "bui", "do", "ho", "ngo",
                 "duong", "ly", "dinh", "truong", "lam", "mai", "trinh", "cao", "doan", "vuong", "luong", "ta"}


ORG_WORDS = re.compile(r"\b(museum|garden|universit|institut|society|group|consortium|hospital|committee|team|"
                       r"laborator|department|center|centre|council|association|foundation|ministry)", re.I)


def _family_first(a, b):
    """both names start with the same Chinese, Korean or Vietnamese surname word: likely printed family name first
    (Han Xin-ming / Han Xin-ning, Nguyen Thanh Phuong / Nguyen Phuong Anh), so the last word is no surname"""
    ta, tb = tokens(a), tokens(b)
    return bool(ta and tb and ta[0] == tb[0] and (_east_asian(ta[0]) or ta[0] in VIET_SURNAMES))


def _shape(name):
    """(given, surname, rest) of a Latin name as printed: given = [(token, is_initial)] in order; surname = the tokens of
    the surname as printed (the words before a comma; else the last full word, its hyphen parts apart, skipping initials
    printed after it as in 'Tebeje NB'); rest = the full words outside the first given part (where a kept surname sits)"""
    if re.search(r"[;:\[\]0-9@/]", name) or len(name.split()) > 6 or ORG_WORDS.search(name):
        return None                                     # an author list, an organisation, a catalogue entry
    name = re.sub(r"\s+et\.?\s+al\.?\s*$", "", name, flags=re.I)
    name = re.sub(r"[()]", " ", name)
    name = re.sub(r"(,?\s*\b(?:%s)\b\.?)+\s*$" % "|".join(DEGREES), "", name, flags=re.I).strip(" ,")
    if "," in name:
        head, tail = name.split(",", 1)
        sur = [t for t, i in _ordered(head) if not i]
        given = _ordered(tail)
        if not sur or not given:
            return None
        allw = [t for t, i in given if not i] + sur
        first = given[0][0] if not given[0][1] else None
        return given, sur, [w for w in allw if w != first] if first else allw
    chunks = [c for c in re.split(r"\s+", name.strip()) if c]
    parsed = [_ordered(c) for c in chunks]
    k = len(parsed) - 1
    while k >= 0 and (not parsed[k] or all(i for t, i in parsed[k])):
        k -= 1                                          # initials after the surname (Tebeje NB, Rajkumar R)
    if k <= 0:
        return None                                     # one word, or only initials before it: no given name to read
    sur = [t for t, i in parsed[k] if not i]
    given = [x for c in parsed[:k] + parsed[k + 1:] for x in c]
    while given and not given[-1][1] and given[-1][0] in PARTICLES and len(given) > 1:
        given = given[:-1]                              # da / van before the surname belongs to it
    if not given:
        return None
    full = [t for t, i in given if not i]
    rest = full[1:] if not given[0][1] else full
    return given, sur, rest + sur


def _given_agree(ga, gb, need_full=True, need_first=True):
    """the given parts of two names agree: every part on one side pairs (same or known variant for full words, an initial
    for a word it starts, the same initial), the other side may have more; the first part of each side pairs; at least
    one pair of full words. Returns the paired full words, or None"""
    if need_full and (not any(not i for t, i in ga) or not any(not i for t, i in gb)):
        return None
    if not ga or not gb:
        return None
    cand = []
    for x, (t, ti) in enumerate(ga):
        for y, (u, ui) in enumerate(gb):
            if not ti and not ui:
                r, why = _given_rel(t, u)
                if r is not None and why not in ("xh?", "hg?"):
                    cand.append((r, x, y))
            elif ti and ui:
                if t == u:
                    cand.append((5, x, y))
            elif (ti and _init_ok(t, u)) or (ui and _init_ok(u, t)):
                cand.append((4, x, y))
    cand.sort()
    ua, ub, full = set(), set(), []
    for r, x, y in cand:
        if x in ua or y in ub:
            continue
        ua.add(x); ub.add(y)
        if r < 4:
            full.append((ga[x][0], gb[y][0]))
    if not ua or (need_full and not full) or (need_first and (0 not in ua or 0 not in ub)):
        return None
    if len(ua) < len(ga) and len(ub) < len(gb):          # parts left over on both sides: they do not agree
        return None
    return full or [(ga[min(ua)][0], gb[min(ub)][0])]


def _name_flags(a, b, level):
    """(given_names_match, surname_in_other_and_given_names_match, notes) for two printed names at CONFLICT or
    DIFFERENT (Result's extra outputs; #3503)"""
    no = (False, False, ())
    if level not in ("CONFLICT", "DIFFERENT"):
        return no
    sa, sb = _script(a), _script(b)
    if {sa, sb} & {"han", "kana", "hangul", "arabic"}:
        return no
    if any(s_ != "latin" and re.search(r"[A-Za-z]", x) for s_, x in ((sa, a), (sb, b))):
        return no                                       # Latin mixed with another script: Hyo Jin 권효진Kwon
    a2 = _to_latin(a) if sa != "latin" else a
    b2 = _to_latin(b) if sb != "latin" else b
    A, B = _shape(a2), _shape(b2)
    if not A or not B:
        return no
    notes = []
    sio = False
    unit = lambda X: {t for t in X[1] if t not in PARTICLES}
    if unit(A) != unit(B) and not _family_first(a2, b2):
        for (x, X), (y, Y) in (((a, A), (b, B)), ((b, B), (a, A))):
            hit = [s for s in X[1] if len(s) >= 2 and s not in PARTICLES and s in Y[2]]
            if not hit:
                continue
            # the given parts agree once the shared surname word is taken out of the other side's given parts
            gx = [g for g in X[0] if g[0] not in hit]
            gy = [g for g in Y[0] if g[0] not in hit]
            pairs = _given_agree(gx, gy, need_full=not FEATURES["sio_initials"], need_first=True)
            if pairs:
                sio = True
                notes.append(f"surname_in_other_and_given_names_match: '{hit[0]}', the surname of '{x}', is in '{y}'; "
                             "given " + ", ".join(f"{p} / {q}" for p, q in pairs))
                break
    gnm = False
    if not any(_surname_rel(s, t)[0] is not None for s in A[1] for t in B[1]):
        full = _given_agree(A[0], B[0])
        if full:
            gnm = True
            notes.append("given_names_match: " + ", ".join(f"{x} / {y}" for x, y in full) + "; surnames "
                         f"{'-'.join(A[1])} / {'-'.join(B[1])} differ")
    return gnm, sio, tuple(notes)


_APOS = str.maketrans({c: "'" for c in "′ʹ＇‵ʾʿˈ՚ꞌ"})


def _clean(name):
    """#3972: marks printed for an apostrophe, a space after an elided article, UTF-8 bytes read as Latin-1"""
    if re.search("[ÃÅÄÐ][\u0080-\u00bf\u2018-\u203a\u20ac\u0152-\u0178]", name):
        for enc in ("cp1252", "latin-1"):
            try:
                name = name.encode(enc).decode("utf-8"); break
            except (UnicodeEncodeError, UnicodeDecodeError):
                pass
    name = re.sub(r"^\W*(?:Principal|Co-?|Senior|Lead)\s*Investigator\s*:\s*", "", name, flags=re.I)
    return re.sub(r"\b([DdLlOo])['’] (?=[A-ZÀ-Þ])", r"\1'", name.translate(_APOS))


def compare(a, b, hints_a=None, hints_b=None):
    """Result(level, reasons), with the extra outputs given_names_match and surname_in_other_and_given_names_match
    (#3503), agreed and near (#3972; samename/near.py)."""
    r = _compare_marks(a, b, hints_a, hints_b)
    if not FEATURES["near"]:
        return r
    a, b = _clean(a or ""), _clean(b or "")
    sa, sb = _script(a), _script(b)
    ok = RANK[r.level] <= RANK["SURNAME_ONLY"]
    if {sa, sb} & {"han", "kana", "hangul", "arabic"}:
        if ok:
            short = any("initials" in x for x in r.reasons)
            r.agreed = ("SURNAME", 1, 0) if r.level == "SURNAME_ONLY" else ("INITIALS", 1, 1) if short else ("FULL", 2, 0)
        elif sa == sb == "han":
            from . import near
            r.near = near.near_han(a, b)
        return r
    from . import near
    x, y = (_ordered(_to_latin(n) if s != "latin" else n) for n, s in ((a, sa), (b, sb)))
    if ok:
        r.agreed = near.agreed(x, y)
    elif not any("generation marks differ" in z for z in r.reasons):
        r.near = near.near(x, y, "," in a, "," in b) or \
            ("surname" if (r.given_names_match or r.surname_in_other_and_given_names_match) and near.rare_given(x, y) else None)
    return r


def _compare_marks(a, b, hints_a=None, hints_b=None):
    """Result(level, reasons) for two printed names, plus Result.given_names_match and
    Result.surname_in_other_and_given_names_match on pairs at CONFLICT or DIFFERENT (read from the printed names alone;
    #3503). hints: {'country': ISO code, 'affiliation': text} per side."""
    a, b = unicodedata.normalize("NFC", a or "").strip(), unicodedata.normalize("NFC", b or "").strip()
    if FEATURES["clean_marks"] and a != b:
        a, b = _clean(a), _clean(b)
        if a == b:
            return Result("FOLD_EQUAL", ["the same letters, damaged or marked differently"])
    rel, raw = None, (a, b)
    if FEATURES["generation_marks"] and a != b:
        (a, ma), (b, mb) = generation.split(a), generation.split(b)
        rel = generation.compare_marks(ma, mb)
    r = _compare(a, b, hints_a, hints_b)
    if rel is None and r.level == "EXACT" and (a, b) != raw:          # 'John Smith Jr.' / 'John Smith Junior'
        r = Result("FOLD_EQUAL", ["generation mark spelled another way"])
    elif rel == "differ" and r.level != "DIFFERENT":                    # Jr. / Sr., II / III, Filho / Neto: Nick,
        r = Result("DIFFERENT", list(r.reasons) + [f"generation marks differ ({generation.show(ma)} / {generation.show(mb)})"])
    elif rel == "one" and RANK[r.level] < RANK["COMPATIBLE"]:           # Iztok Fister Jr. / Iztok Fister
        r = Result("COMPATIBLE", list(r.reasons) + [
            f"one name carries a generation mark the other lacks ({generation.show(ma)} / {generation.show(mb)})"])
    if rel != "differ" and (a, b) != raw and (rel == "one" or RANK[r.level] > RANK["COMPATIBLE"]):
        kept = _compare(*raw, hints_a, hints_b)     # the mark word read as a name word, as Brazilian citation forms
        if RANK[kept.level] < min(RANK[r.level], RANK["SURNAME_ONLY"]):   # use it when it accepts: 'Jair B. Neto' /
            r, (a, b) = kept, raw                   # 'Jair Borges Barbosa Neto', 'MARIA NETO' / 'Maria de Fátima
                                                    # Canteiro Neto' (Neto a surname); 'Filho, Antonio Pereira'
    if not FEATURES["name_flags"] or r.level not in ("CONFLICT", "DIFFERENT"):
        return r
    gnm, sio, notes = _name_flags(a, b, r.level)
    if gnm or sio:
        return Result(r.level, r.reasons, gnm, sio, notes)
    return r


def rarity(name):
    """{folded token: number of distinct printed names in OpenAlex using it} (tokens used by < 10 names: 9)"""
    fr = swaps._freq()
    return {t: fr.get(t, swaps.ABSENT) for t in tokens(name)}


from .aff import compare_aff  # noqa: E402,F401  (oxjob #3107: printed affiliations)
from .journal import compare_journal  # noqa: E402,F401  (oxjob #3511: printed journal names)
