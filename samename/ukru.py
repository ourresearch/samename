"""Vendored from oxjob #2186 (one profile per paper) work/ukru_rule/names.py, 3 Dec 2026, by #2844; only the data path
changed (tables in samename/data: ukru_table_checked.json, ukru_wikidata_patr_bases.json). Keep in step with #2186.
"""
"""#2186 uk/ru layout rule: the name test (strict) and the table it trusts.

A "language copy" is one person printed again in another language on the same byline: Кулик, Ірина Володимирівна
(Ukrainian) / Кулик, Ирина Владимировна (Russian) / Kulyk, Iryna V. (English, romanized). Two names are copies when:

  surname   Cyrillic-Cyrillic: within edit distance 2 after folding (1 when the shorter has 3-4 letters, equal when
            shorter); Cyrillic-Latin: the Latin form is a standard romanization of the Cyrillic (Ukrainian national 2010,
            Russian BGN/PCGN or passport style, with per-letter alternatives), or within edit distance 1 of one.
  the rest  pair up one to one in order (given name, patronymic), each pair:
            full-full    equal after folding, or a table mapping the strict check accepts (given names: Wikidata confirmed
                         that Russian form; patronymics: equal after folding, or built by rule from an accepted given-name
                         pair, see patronymics())
            full-initial the initial is the first letter of the full form or of an accepted mapped form
            initial-initial equal after folding; М/Н and О/А swaps only when the work prints some name in Ukrainian
            Latin parts: a romanization of the Cyrillic part (or of its accepted mapped forms); initials by first letters
Fold = lowercase, і ї й -> и, є ё э -> е, ґ -> г, ы -> и, ў -> у, drop ь ъ and apostrophes (mine_ukru.py's, plus ў).
"""
import collections, json, os, re, unicodedata

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")   # samename: tables shipped in the package
FOLD = str.maketrans({"і": "и", "ї": "и", "й": "и", "є": "е", "ё": "е", "э": "е", "ґ": "г", "ы": "и", "ў": "у",
                      "ь": None, "ъ": None, "’": None, "ʼ": None, "'": None})
UK = re.compile(r"[іїєґІЇЄҐ]")
CYR = re.compile(r"[Ѐ-ӿ]")
LAT = re.compile(r"[A-Za-zÀ-ɏ]")
# garbled encoding (UTF-8 read as cp1251: "РђР»РµРєСЃ"). A single Р/С + і/ї/є/ґ/ё pair is also real Ukrainian or
# Russian (Сіренко, Рёрих), so it takes two such pairs, or a character no personal name has.
MOJI_PAIR = re.compile(r"[РС][ЂЃ‚ѓ„…†‡€‰Љ‹ЊЌЋЏђ‘’“”•–—™љ›њќћџЎўЈ¤Ґ¦§Ё©Є«¬®Ї°±Ііґµ¶·ё№є»јЅѕї]")
MOJI_CHAR = re.compile(r"[ЂЃ‚ѓ„…†‡€‰Љ‹ЊЌЋЏђ‘“”•™љ›њќћџЈ¤¦§©«¬®°±µ¶·№»јЅѕ\ufffd]")


def mojibake(x):
    return bool(MOJI_CHAR.search(x)) or len(MOJI_PAIR.findall(x)) >= 2
PATR_END = re.compile(r"(ович|евич|євич|йович|ьович|івна|ївна|овна|евна|ична|авіч|евіч|аўна|еўна)\Z")
INIT_SWAPS = {("м", "н"), ("н", "м"), ("о", "а"), ("а", "о")}


def fold(t):
    return t.lower().translate(FOLD)


def lev(a, b, cap=99):
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


# ---------- patronymics by rule (used to check the mined table, never to invent mappings) ----------
RU_IRREG = {"михаил": ["михайлович", "михайловна"], "яков": ["яковлевич", "яковлевна"], "лев": ["львович", "львовна"],
            "павел": ["павлович", "павловна"], "илья": ["ильич", "ильинична"], "кузьма": ["кузьмич", "кузьминична"],
            "фома": ["фомич", "фоминична"], "лука": ["лукич", "лукинична"],
            "савва": ["саввич", "саввична"], "никита": ["никитич", "никитична", "никитович", "никитовна"], "петр": ["петрович", "петровна"], "пётр": ["петрович", "петровна"]}
UK_IRREG = {"микола": ["миколайович", "миколаївна"], "яків": ["якович", "яківна"], "лев": ["львович", "львівна"],
            "ілля": ["ілліч", "іллівна"], "кузьма": ["кузьмич", "кузьмівна"], "хома": ["хомич", "хомівна"],
            "лука": ["лукич", "луківна"], "сава": ["савич", "савівна"], "григорій": ["григорович", "григорівна"]}
BE_IRREG = {"мікалай": ["мікалаевіч", "мікалаеўна"]}


def ru_patr(g):
    g = g.lower()
    if g in RU_IRREG:
        return set(RU_IRREG[g])
    if g.endswith("ий"):
        b = g[:-2]
        return {b + "ьевич", b + "иевич", b + "ьевна", b + "иевна"}
    if g[-1] == "й":
        return {g[:-1] + "евич", g[:-1] + "евна"}
    if g[-1] == "ь":
        return {g[:-1] + "евич", g[:-1] + "евна"}
    if g[-1] in "ая":
        b = g[:-1]
        return {b + "ич", b + "ович", b + "ична", b + "инична", b + "овна"}
    if g[-1] in "жшчщц":
        return {g + "евич", g + "евна", g + "ович", g + "овна"}
    return {g + "ович", g + "овна"}


def uk_patr(g):
    g = g.lower()
    if g in UK_IRREG:
        return set(UK_IRREG[g])
    if g[-1] == "й":
        return {g + "ович", g[:-1] + "ївна"}
    if g[-1] == "о":
        return {g[:-1] + "ович", g[:-1] + "івна"}
    if g[-1] == "ь":
        return {g + "ович", g[:-1] + "івна"}
    if g[-1] in "ая":
        b = g[:-1]
        return {b + "ович", b + "ич", b + "івна"}
    out = {g + "ович", g + "івна"}
    if len(g) >= 4 and g[-2] == "і":  # Федір -> Федорович, Антін -> Антонович
        o = g[:-2] + "о" + g[-1]
        out |= {o + "ович", o + "івна"}
    return out


def be_patr(g):
    g = g.lower()
    if g in BE_IRREG:
        return set(BE_IRREG[g])
    if g[-1] in "йь":
        return {g[:-1] + "евіч", g[:-1] + "еўна"}
    if g[-1] in "ая":
        return {g[:-1] + "іч", g[:-1] + "ічна"}
    return {g + "авіч", g + "аўна", g + "овіч", g + "оўна"}


# ---------- the table, with a strict status per (uk, ru) form ----------
def load_table(path=None):
    """{'given': {(uk, ru): status}, 'patronymic': {(uk, ru): status}} with status one of
    fold | wikidata | built (patronymic from an accepted given pair) | unchecked | conflict | unknown.
    Wikidata given-name results are read from ukru_table_checked.json (wikidata_check.py) and the second-round file
    wikidata_patr_bases.json (ukru_rule/patronymic_check.py), when present."""
    t = json.load(open(path or f"{D}/ukru_table_checked.json"))
    extra = {}
    if os.path.exists(f"{D}/ukru_wikidata_patr_bases.json"):
        extra = json.load(open(f"{D}/ukru_wikidata_patr_bases.json"))  # {uk given: [ru labels]}
    given = {}
    for uk, v in t["given"].items():
        wd = set(v.get("wikidata_ru", []))
        for ru in v["ru"]:
            if fold(uk) == fold(ru):
                st = "fold"
            elif fold(ru) in {fold(x) for x in wd}:
                st = "wikidata"
            else:
                st = {"confirmed": "unknown", "conflict": "conflict"}.get(v.get("wikidata"), v.get("wikidata", "unknown"))
                if v.get("wikidata") == "confirmed":
                    st = "conflict"  # Wikidata knows the name, not this Russian form (сабіна -> галина)
            given[(uk, ru)] = st
    ok_given = {k for k, s in given.items() if s in ("fold", "wikidata")}
    # second-round bases: given names not in the mined table, checked on Wikidata for the patronymic check only
    base_pairs = set(ok_given)
    for uk, rus in extra.items():
        for ru in rus:
            base_pairs.add((uk, ru))
    built = collections.defaultdict(set)  # folded (uk patr, ru patr) -> base pairs
    for uk, ru in base_pairs:
        for pu in uk_patr(uk) | be_patr(uk):
            for pr in ru_patr(ru):
                built[(fold(pu), fold(pr))].add(f"{uk}->{ru}")
    patr = {}
    for uk, v in t["patronymic"].items():
        for ru in v["ru"]:
            if fold(uk) == fold(ru):
                st = "fold"
            elif (fold(uk), fold(ru)) in built:
                st = "built"
            else:
                st = "unchecked"
            patr[(uk, ru)] = st
    return {"given": given, "patronymic": patr, "built_from": built}


class NameTest:
    """strict=True: only fold-equal parts and table mappings whose status is in OK (wikidata / built / fold)."""

    def __init__(self, table=None, ok=("fold", "wikidata", "built"), init_swaps=True):
        self.t = table or load_table()
        self.map = collections.defaultdict(set)  # folded -> folded forms it may map to (accepted only)
        for role in ("given", "patronymic"):
            for (uk, ru), st in self.t[role].items():
                if st in ok:
                    self.map[fold(uk)].add(fold(ru))
                    self.map[fold(ru)].add(fold(uk))
        self.init_swaps = init_swaps
        self.forenames = {fold(w) for role in ("given", "patronymic") for k in self.t[role] for w in k}
        self.raw = collections.defaultdict(set)  # folded -> unfolded spellings (for romanizing mapped forms)
        for role in ("given", "patronymic"):
            for (uk, ru), st in self.t[role].items():
                if st in ok:
                    self.raw[fold(uk)].add(ru)
                    self.raw[fold(ru)].add(uk)

    def is_forename(self, x):
        """a known given name or patronymic (any table row, any status) or a patronymic-shaped word: never a fuzzy surname"""
        f = fold(x)
        return f in self.forenames or bool(PATR_END.search(x.lower()))

    # ----- Cyrillic vs Cyrillic -----
    def part_ok(self, x, y, uk_ctx):
        fx, fy = fold(x), fold(y)
        if not fx or not fy:
            return False  # a part that folds to nothing (a lone ь)
        if len(fx) > 1 and len(fy) > 1:
            return fx == fy or fy in self.map.get(fx, ())
        if len(fx) == 1 and len(fy) == 1:
            return fx == fy or (self.init_swaps and uk_ctx and (fx, fy) in INIT_SWAPS)
        i, full = (fx, fy) if len(fx) == 1 else (fy, fx)
        return full[0] == i or any(f[0] == i for f in self.map.get(full, ()))

    # ----- Cyrillic vs Latin -----
    def lat_part_ok(self, cyr, lat):
        """cyr: a Cyrillic part (full or initial); lat: a Latin part (lowercase, no diacritics). Initials compare by
        first letters (Ю ~ Yu / Iu / Y); full forms by romanization of the part or of its accepted mapped forms."""
        forms = {f for f in {cyr.lower()} | {r.lower() for r in self.raw.get(fold(cyr), ())} if f}
        if not lat or not forms:
            return False
        if len(cyr) == 1 or len(lat) <= 2:
            return any(init_compat(f[0], lat) for f in forms)
        return any(rom_match(f, lat, 1) for f in forms)


ROM_ALT = {"а": ["a"], "б": ["b"], "в": ["v", "w"], "г": ["h", "g"], "ґ": ["g"], "д": ["d"], "е": ["e", "ye", "ie"],
           "є": ["ie", "ye", "je", "e"], "ё": ["e", "yo", "io", "jo", "ye"], "ж": ["zh", "z", "j"], "з": ["z"],
           "и": ["y", "i"], "і": ["i", "y"], "ї": ["i", "yi", "ji", "ji"], "й": ["i", "y", "j", ""], "к": ["k"],
           "л": ["l"], "м": ["m"], "н": ["n"], "о": ["o"], "п": ["p"], "р": ["r"], "с": ["s"], "т": ["t"], "у": ["u"],
           "ф": ["f"], "х": ["kh", "h", "ch", "x"], "ц": ["ts", "c", "tz", "cz"], "ч": ["ch", "tch", "c"],
           "ш": ["sh", "s"], "щ": ["shch", "sch", "shh", "sc"], "ь": ["", "'", "i"], "ъ": ["", "'"], "ы": ["y", "i"],
           "э": ["e"], "ю": ["iu", "yu", "ju"], "я": ["ia", "ya", "ja"], "ў": ["u", "w"], "'": [""], "’": [""],
           "ʼ": [""], "-": ["-", ""]}
UA2010 = {"а": "a", "б": "b", "в": "v", "г": "h", "ґ": "g", "д": "d", "е": "e", "є": "ie", "ж": "zh", "з": "z", "и": "y",
          "і": "i", "ї": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s",
          "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ь": "", "ю": "iu",
          "я": "ia", "'": "", "’": "", "ʼ": "", "ё": "e", "ы": "y", "э": "e", "ъ": "", "ў": "u", "-": "-"}
UA2010_INIT = {"є": "ye", "ї": "yi", "й": "y", "ю": "yu", "я": "ya"}
BGN = {"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh", "з": "z", "и": "i", "й": "y",
       "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f",
       "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu",
       "я": "ya", "і": "i", "ї": "yi", "є": "ye", "ґ": "g", "ў": "w", "'": "", "’": "", "ʼ": "", "-": "-"}


def romanize(word, system):
    w = word.lower()
    if system == "ua2010":
        out = [UA2010_INIT.get(w[0], UA2010.get(w[0], w[0]))] + [UA2010.get(c, c) for c in w[1:]]
        return "".join(out).replace("zgh", "zgh")
    return "".join(BGN.get(c, c) for c in w)


_rx_cache = {}


def rom_regex(word):
    w = word.lower()
    if w not in _rx_cache:
        _rx_cache[w] = re.compile("".join("(?:" + "|".join(re.escape(a) for a in sorted(ROM_ALT.get(c, [c]), key=len, reverse=True)) + ")" for c in w) + r"\Z")
    return _rx_cache[w]


def rom_match(cyr, lat, tol=1):
    """Latin word lat is a romanization of Cyrillic word cyr: matches the per-letter alternatives exactly, or is within
    `tol` edits of the Ukrainian-2010 or BGN form."""
    lat = lat.lower()
    if rom_regex(cyr).match(lat):
        return True
    if tol and len(lat) >= 4:
        return any(lev(romanize(cyr, s), lat, tol) <= tol for s in ("ua2010", "bgn"))
    return False


def init_compat(cyr_letter, lat):
    """a Latin initial or word fits a Cyrillic initial letter: 'yu' / 'y' / 'yurii' for Ю, 'h' / 'g' for Г"""
    lat = lat.lower()
    return any(a and (lat.startswith(a) or (len(lat) <= 2 and a.startswith(lat)))
               for a in ROM_ALT.get(cyr_letter.lower(), [cyr_letter.lower()]))


def deaccent(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def parts(name):
    """word parts, hyphenated words kept whole, apostrophes dropped"""
    s = re.sub(r"['’ʼ`]", "", unicodedata.normalize("NFC", name or ""))
    return [t.strip("-") for t in re.split(r"[^\w-]+", s) if t.strip("-") and not t.strip("-").isdigit()]


# Look-alike letters across scripts ("homoglyphs"): a Latin name typed with a Cyrillic і or М ("Darіa", "V. М."),
# a Cyrillic name with a Latin e ("Муравлeв"). Only these shared shapes are mapped.
CYR2LAT = {"а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j", "ѕ": "s",
           "ё": "ë", "ї": "ï", "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P",
           "С": "C", "Т": "T", "Х": "X", "І": "I", "Ј": "J", "Ѕ": "S", "Ї": "Ï"}
LAT2CYR = {v: k for k, v in CYR2LAT.items()}


def unhomoglyph(name):
    """map look-alike letters to the name's own script. The script is decided by the letters that have no
    look-alike (V, D, r in 'Darіa'; л, в in 'Муравлeв'); a name with such letters from both scripts, or none, is
    returned unchanged. Used for matching only: the kept seat keeps the name as printed."""
    if not name or not (CYR.search(name) and LAT.search(name)):
        return name
    u_lat = any(LAT.match(c) and c not in LAT2CYR for c in name)
    u_cyr = any(CYR.match(c) and c not in CYR2LAT for c in name)
    if u_lat == u_cyr:
        return name
    out = "".join(CYR2LAT.get(c, c) for c in name) if u_lat else "".join(LAT2CYR.get(c, c) for c in name)
    return out if not (CYR.search(out) and LAT.search(out)) else name


def script(name):
    c, l = bool(CYR.search(name or "")), bool(LAT.search(name or ""))
    return "cyr" if c and not l else ("lat" if l and not c else ("mixed" if c and l else "none"))


def lang(name):
    """uk / be / ru (Cyrillic without Ukrainian or Belarusian letters) / lat / ..."""
    s = script(name)
    if s != "cyr":
        return s
    if "ў" in name.lower():
        return "be"
    return "uk" if UK.search(name) else "ru"


def surname_ok_cyr(s, t):
    fs, ft = fold(s), fold(t)
    if fs == ft:
        return True
    short = min(len(fs), len(ft))
    if short < 3:
        return False
    return lev(fs, ft, 2) <= (2 if short >= 5 else 1)


def surname_ok_lat(cyr, lat):
    return len(cyr) >= 2 and len(lat) >= 2 and rom_match(cyr, lat, 1 if len(lat) >= 5 else 0)


def surname_slots(raw, ps):
    """which parts may be the surname: the one before a comma ('Кулик, Ірина'); else the only full word among initials
    ('О. В. Грищенко'); else any full word"""
    if "," in raw:
        head = parts(raw.split(",")[0])
        if len(head) == 1:
            return [0]
    full = [i for i, x in enumerate(ps) if len(x) >= 2]
    return full


def same_person(nt, a, b, uk_ctx):
    """Name test for two seats' printed names. Returns (ok, why)."""
    if not a or not b:
        return False, "blank"
    if mojibake(a) or mojibake(b):
        return False, "mojibake"
    sa, sb = script(a), script(b)
    if sa == "lat" and sb == "cyr":
        a, b, sa, sb = b, a, sb, sa
    if sa != "cyr" or sb not in ("cyr", "lat"):
        return False, f"script {sa}/{sb}"
    pa = parts(a)
    pb = parts(b) if sb == "cyr" else [deaccent(x).lower().replace("x", "ks") for x in parts(b)]
    # one copy may omit the patronymic (Gryshchenko, Olga / Грищенко, Ольга Валентиновна): 2 parts vs 3
    if not (2 <= len(pa) <= 4 and 2 <= len(pb) <= 4) or abs(len(pa) - len(pb)) > 1 or (len(pa) != len(pb) and min(len(pa), len(pb)) != 2):
        return False, "part count"
    ia, ib = surname_slots(a, pa), surname_slots(b, pb)
    for i in ia:
        s = pa[i]
        for j in ib:
            t = pb[j]
            if sb == "cyr":
                ok = surname_ok_cyr(s, t) and (fold(s) == fold(t) or not (nt.is_forename(s) or nt.is_forename(t)))
            else:
                ok = rom_match(s, t, 0) if nt.is_forename(s) else surname_ok_lat(s, t)  # fuzzy only for non-forenames
            if not ok:
                continue
            ra, rb = pa[:i] + pa[i + 1:], pb[:j] + pb[j + 1:]
            short = "" if len(ra) == len(rb) else "_nopatr"  # zip compares the given names only
            if sb == "cyr":
                if all(nt.part_ok(x, y, uk_ctx) for x, y in zip(ra, rb)):
                    return True, "cyr" + short
            else:
                if all(nt.lat_part_ok(x, y) for x, y in zip(ra, rb)):
                    return True, "lat" + short
    return False, "parts"
