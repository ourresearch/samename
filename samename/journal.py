"""compare_journal: are two printed journal (source) names the same journal? (oxjob #3511)

DEPRECATED (Nick, 16 Dec 2026). Its intended use, a journal feature for AER seat matching, is served by comparing the
two works' source ids (FEATURES.md #17 in oxjob #3216): on 7,339 same-ORCID and 27,472 namesake seat pairs, 96.5% of
pairs had a source id on both works, and name comparison added a same-journal call beyond the ids on 4 same-author
pairs (1 right). Kept working and tested for old callers; no further rule rounds, no LR fit. #3511 EXPLORE § 11.

    from samename import compare_journal
    r = compare_journal("J. Am. Chem. Soc.", "Journal of the American Chemical Society")
    r.level, r.lr, r.reasons   # 'EXACT', <likelihood ratio, None until fitted>, ['abbreviations']

Scope (proposed 15 Dec 2026, mirrors #3107's compare_aff, waits for Nick's yes): same JOURNAL NAME, i.e. the same title
however it is printed. Strings only: no ISSN, publisher or source id in, so it can check (and one day replace) the
display-name fallback that binds a location to a source (walden CreateLocationsWithSources, #828 / #1891).
Levels, strongest first:
  EXACT      the same title, however printed: case, accents, punctuation and spacing (walden's letters-and-digits
             key), '&' / 'and', a leading 'The', ISO 4 / NLM abbreviations (J. Am. Chem. Soc.), words run together
             (Bio Medical / Biomedical), a medium qualifier ((Print), (Online)), a place or start-year qualifier on one
             side only (Buildings (Basel)), an acronym added (Jurnal Metafora Pendidikan (JMP)), volume / issue / pages /
             year tails (Vol 3, Iss 1, Pp 41-46 (2006)), a conference's year and ordinal (2015 5th International ...).
  SUBTITLE   one name is the other plus a subtitle after ':', ' - ', '. ', '/' or ' = ' (Espacialidades / Espacialidades.
             Revista de temas contemporaneos ...), or, with no separator printed, plus a type word and more
             (Sainsmat / Sainsmat Jurnal Ilmiah Ilmu Pengetahuan Alam).
  RELATED    one title family, another section or series: Physical Review A / Physical Review B; Journal of Physics /
             Journal of Physics: Conference Series; one main title with two different subtitles (Vestnik ... Seriya X /
             Seriya Y; Fudan xuebao. Yixue ban / Ziran kexue ban).
  DIFFERENT  anything else, including the same title with another place or start year (Acta Chem Scand (1989) / (1947))
             and names in two scripts (a translation needs the registry tables: family 2, not built).
  NO_NAME    a string that names no journal: empty after cleaning, an ISSN, a DOI or URL, only a generic word (Journal,
             Proceedings, Unknown): no evidence either way.
How likely each level is for one journal vs two (likelihood ratios) is measured on judged pairs, not set here (lr is
None until build/calibrate_journal.py has fitted it). Zero LLM calls.

Tables (build/journal_tables.py, from public data): journal_abbr.tsv (contractions and one-letter abbreviations seen in
NLM's title / ISO abbreviation pairs: Natl = national, Jpn = japan, J = journal), journal_abbr_tokens.txt (words NLM
uses only as abbreviations: phys, chem, biol), journal_words.tsv (words of OpenAlex source names, so 'Cell' is a word
and is not read as an abbreviation of 'Cellular' unless the name is printed in abbreviated style).
"""
import collections
import csv
import functools
import html
import os
import re
import unicodedata
import warnings

from .text import DATA, fold

LEVELS = ["EXACT", "SUBTITLE", "RELATED", "DIFFERENT", "NO_NAME"]
RANK = {lv: i for i, lv in enumerate(LEVELS)}
JournalResult = collections.namedtuple("JournalResult", "level lr reasons")

STOP = set("""of the and in on for a an at to with from by de du des la le les l d et en pour sur del las los el y e
da do das dos em para der die das und fur zur zum im di della delle dello degli per i il lo het een van voor
en og och den dem af nel nella nelle sul sulla contro tra fra dan serta untuk dari pada bagi yang dalam""".split()) | {"&", "+"}
CONJ = {"and", "&", "+", "und", "et", "y", "e", "en", "og", "och", "dan", "serta"}
GENERIC = {"journal", "journals", "jurnal", "revista", "revue", "rivista", "zeitschrift", "proceedings", "proceeding",
           "conference", "unknown", "none", "null", "nan", "na", "n", "a", "other", "others", "misc", "miscellaneous",
           "article", "articles", "paper", "papers", "thesis", "theses", "dissertation", "dissertations", "repository",
           "ebook", "ebooks", "book", "books", "volume", "issue", "series", "abstract", "abstracts", "preprint",
           "untitled", "test", "periodical", "magazine", "bulletin", "newsletter", "report", "reports"}
MEDIUM = {"print", "printed", "online", "on", "line", "internet", "electronic", "en", "ligne", "cd", "rom", "web",
          "digital", "impresa", "impreso", "ed", "edition", "en", "linea", "linha", "eletronica", "electronica",
          "elektronische", "ausg", "ausgabe", "edizione", "version", "media", "dvd", "edn",
          "suspected", "hijacked",                                  # OpenAlex's '(suspected hijacked)' note
          "english", "french", "spanish", "chinese", "russian", "german", "japanese", "portuguese", "korean"}
SECTION_WORDS = {"section", "sect", "sec", "series", "ser", "serie", "part", "pt", "teil", "seccion", "secao",
                 "sezione", "reihe", "seria", "cast", "chast", "partie", "sectio", "fascicula", "fasc", "zeszyt",
                 "ban", "серия", "сер", "раздел", "часть", "секция", "supplement", "supplementum", "suppl"}
EVENT_WORDS = {"conference", "workshop", "symposium", "congress", "meeting", "colloquium", "seminar", "summit",
               "convention"}   # not 'proceedings': Proceedings of the National Academy of Sciences is no conference
CONF_WORDS = EVENT_WORDS | {"proceedings", "forum"}     # names whose years and ordinals are an edition, not the title
TYPE_WORDS = {"journal", "jurnal", "jornal", "revista", "revue", "rivista", "zeitschrift", "dergisi", "magazine",
              "bulletin", "boletin", "boletim", "tijdschrift", "tidsskrift", "czasopismo", "casopis", "zhurnal",
              "vestnik", "majalah", "international"}
GENERIC_TYPE = {"journal", "jurnal", "jornal", "revista", "revue", "rivista", "zeitschrift", "dergisi", "majalah",
                "مجله", "مجلة", "فصلنامه", "دوفصلنامه", "ماهنامه"}        # Persian / Arabic: journal, quarterly, biannual, monthly
TITLE_WORDS = {"annals", "annales", "anales", "anais", "annali", "acta", "studia", "scripta", "transactions",
               "commentationes", "folia", "bulletin", "proceedings", "zeszyty", "prace", "trudy", "izvestiya"}
ORG_WORDS = {"university", "universitat", "universidad", "universidade", "universite", "universita",
             "college", "press", "publishing", "publications", "publisher", "publishers"}
ONE_HAND = {"a": {"america"}}
BRAND_RARE = 10     # a word in < 10 source names reads as a brand ('Konversi' / 'JURNAL KONVERSI'); 'Fire' (66) does not
WORD_COMMON = 100   # a word in >= 100 source names is a whole word, never read as an abbreviation unless cut with '.'   # U S A = United States of America (NLM's equal-length pairs rarely show it)
ROMAN = re.compile(r"^(?=[ivxlc]+$)c{0,3}(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})$")
ORDINAL_WORDS = ("first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|"
                 "fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth|twenty[- ]?\\w+|"
                 "thirtieth|thirty[- ]?\\w+|fortieth|forty[- ]?\\w+|fiftieth|fifty[- ]?\\w+")

URL = re.compile(r"(?i)\b(?:https?://|www\.)\S+")
ARK = re.compile(r"(?i)\bark:/\S+")
NEWSERIES = re.compile(r"(?i)[\s:.,;]*\b(?:new|nuova|nouvelle|nueva|nova|neue|prima|seconda|terza|quarta|quinta|sesta|"
                       r"settima|first|second|third|fourth|fifth|sixth|seventh|\d+(?:st|nd|rd|th|a|e|ª|º))"
                       r"\s+(?:series|serie|série|folge|reihe)\b\.?"
                       r"(?=\s*(?:[:;,.]|$))")
DOI = re.compile(r"(?i)\b(?:doi:\s*)?10\.\d{4,9}/\S+")
ISSN = re.compile(r"\b\d{4}-?\d{3}[\dXx]\b")
EMAIL = re.compile(r"\S+@\S+\.\w+")
CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
# volume / issue / pages tails: 'Vol 3, Iss 1, Pp 41-46 (2006)', '; Vol. 11 No. 3(41) (2021): ...', 'No. 14', ': 1, 2024'
VOLTAIL = re.compile(r"(?i)[\s,;.:(\[]*\b(?:vol(?:ume|\.)?|iss(?:ue)?|no|nr|n[°º]|n(?=\.\s*\d)|n[uú]m(?:ero|ber|\.)?|pp?|pages?|"
                     r"y[ıi]l|say[ıi]|cilt|"
                     r"tome|tomo|t|bd|band|jg|jahrgang|suppl(?:ement)?|año|ano|god|том|вып(?:уск)?|№)[.:]?\s*"
                     r"(?:(?-i:[A-Z][A-Za-z]{0,2})\s+\d|\d|[IVXLC]+\b).*$")   # 'Iss Rg 15'; never 'the 4th' or 'Theol'
NUMTAIL = re.compile(r"[\s,;:.(\[/-]*[^\w]*(?:\d[\d\s,;:./()\[\]-]*)$")         # a tail with digits and no letters
COLONTAIL = re.compile(r"\s*:\s*(?:[IVXLC]+|\d+)(?:\s*,\s*\d+)*\s*,\s*(?:1[5-9]|20)\d\d\s*\.?\s*$")
ARABIC = str.maketrans({"ی": "ي", "ى": "ي", "ک": "ك", "ە": "ه"})   # Persian / Arabic letter forms of one word
KANJI = dict(zip("一二三四五六七八九", "123456789"))
VOLPAIR = re.compile(r"(?i)\b(?:vol(?:ume)?|iss(?:ue)?|no|nr|n[uú]m(?:ero|ber)?|pp?|pages?|y[ıi]l|say[ıi]|cilt|"
                     r"tome|tomo|band|jahrgang|año|ano|том|вып(?:уск)?)[.:]?\s*(?:\d+|[IVXLC]+\b)")
YEAR = re.compile(r"(?<![\d.])['’]?(?:1[89]|20)\d\d(?![\d.])")
TOKEN = re.compile(r"[^\W_]+")


@functools.lru_cache(maxsize=1)
def _tables():
    one, contract = collections.defaultdict(set), collections.defaultdict(set)
    p = os.path.join(DATA, "journal_abbr.tsv")
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"):
            (one if len(r["abbr"]) == 1 else contract)[r["abbr"]].add(r["word"])
    p = os.path.join(DATA, "journal_abbr_tokens.txt")
    abbr_tok = set(open(p, encoding="utf-8").read().split()) if os.path.exists(p) else set()
    p = os.path.join(DATA, "journal_words.tsv")
    counts = {}
    if os.path.exists(p):
        for l in open(p, encoding="utf-8"):
            w, n = l.rstrip("\n").split("\t")
            counts[w] = int(n)
    # words NLM uses as abbreviations that are rare as whole words in source names (Dent, Med, Sci; not Cell, Art)
    abbr_tok = {t for t in abbr_tok if counts.get(t, 0) < WORD_COMMON}
    return one, contract, abbr_tok, counts


def _kanji(m):
    t = m.group(0)
    if "十" not in t:
        return "".join(KANJI[c] for c in t)
    a, _, b = t.partition("十")
    return str(int(KANJI.get(a, "1")) * 10 + int(KANJI.get(b, "0")))


def _roman(t):
    if not t or not ROMAN.match(t):
        return None
    v = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
    n = 0
    for i, c in enumerate(t):
        n += -v[c] if i + 1 < len(t) and v[c] < v[t[i + 1]] else v[c]
    return n


def _words(s):
    """folded word tokens (letters or digits; any script), possessive 's dropped, apostrophes inside words dropped"""
    s = re.sub(r"(?<=第)[一二三四五六七八九十]+|[一二三四五六七八九十]+(?=[部編巻号集])", _kanji, s or "")
    s = re.sub(r"(?<=\w)['’ʼʹ]s\b", "", s)
    s = re.sub(r"(?<=\w)['’ʼʹ`´](?=\w)", "", s)
    s = re.sub(r"(?<=[\u30a0-\u30ff])[-－‐ｰ](?=[\u30a0-\u30ff])", "ー", s).translate(ARABIC)
    return [t for t in TOKEN.findall(fold(s))]


def _key(s):
    """walden's normalized_source_name: lowercase letters and digits only (CreateLocationsWithSources)"""
    return re.sub(r"[^\w]|_", "", (s or "").lower())


def _clean(s):
    """(cleaned text, noise reasons): entities, control characters, URLs / DOIs / ISSNs / e-mails, volume and issue
    tails, a conference's year and ordinal"""
    why = []
    s = html.unescape(html.unescape(s or ""))
    s = unicodedata.normalize("NFKC", CTRL.sub(" ", s.replace("\\n", " ").replace("\\t", " ")))
    t = EMAIL.sub(" ", URL.sub(" ", DOI.sub(" ", ARK.sub(" ", s))))
    t2 = ISSN.sub(" ", t)
    if t2 != s:
        why.append("identifier dropped")
    s = t2
    t = NEWSERIES.sub(" ", s)
    if t != s and re.search(r"[^\W\d_]", t):
        s, why = t, why + ["'new series' note dropped"]
    s = re.sub(r"([^\W\d_]+)\s*/\s*([^\W\d_]+)", lambda m: m.group(1) if fold(m.group(1)) == fold(m.group(2)) else m.group(0), s)
    m = COLONTAIL.search(s)
    if m and re.search(r"[^\W\d_]", s[:m.start()]):
        s, why = s[:m.start()], why + ["volume / issue dropped"]
    m = VOLTAIL.search(s)
    if m and m.start() > 0 and re.search(r"[^\W\d_]", s[:m.start()]):
        s, why = s[:m.start()], why + ["volume / issue dropped"]
    elif m and not re.search(r"[^\W\d_]", s[:m.start()]):
        rest = VOLPAIR.sub(" ", s)
        if not re.search(r"[^\W\d_]{3,}", rest):                  # 'Yıl: 2016 Sayı: 2', not 'Volume 4: Energy ...'
            s, why = "", why + ["volume / issue dropped"]
    words = set(_words(s))
    if words & CONF_WORDS:
        t = s
        if words & EVENT_WORDS:
            t = re.sub(r"(?i)^\s*(?:proc(?:eedings|\.)?\s+of\s+(?:the\s+)?|conference\s+record\s+of\s+(?:the\s+)?)", "", t)
        t = YEAR.sub(" ", t)
        t = re.sub(r"(?i)\b\d+\s*(?:st|nd|rd|th|e|er|eme|ème|°|º)\b\.?", " ", t)
        t = re.sub(rf"(?i)\b(?:{ORDINAL_WORDS})\b", " ", t)
        if t != s and re.search(r"[^\W\d_]", t):
            s, why = t, why + ["conference edition (year / ordinal) dropped"]
    for _ in range(3):
        m = NUMTAIL.search(s)
        if m and re.fullmatch(r"\s*\(\s*(?:1[5-9]|20)\d\d\s*\)\s*", m.group(0)):
            m = None                                                   # '(1947)': a start-year qualifier, kept
        if (m and m.start() > 0 and re.search(r"[^\W\d_]", s[:m.start()]) and not re.search(r"\b[A-Za-z]+\s*\d+$", s)
                and s[:m.start()].count("(") == s[:m.start()].count(")")):
            s, why = s[:m.start()], why + ["volume / issue dropped"]
        t = re.sub(r"[\s,;:]+(?:1[89]|20)\d\d[\s.]*$", "", s)         # trailing ', 2019' (not '(1989)': a qualifier)
        if t != s and re.search(r"[^\W\d_]", t):
            s, why = t, why + ["year dropped"]
    s = re.sub(r"\(\s*\)", " ", s)
    return re.sub(r"\s+", " ", s).strip(" ,;:/=-.").strip(), sorted(set(why))


Parsed = collections.namedtuple("Parsed", "text toks abbr bounds quals lead script eq")


def _script(s):
    for c in s:
        if c.isalpha():
            n = unicodedata.name(c, "")
            if not n.startswith("LATIN"):
                return n.split()[0]
    return "LATIN"


def _tok_info(text):
    """content tokens of text with (may be an abbreviation, starts a new part) flags"""
    one, contract, abbr_tok, words = _tables()
    out = []
    prev_end, prev_tok = 0, None
    for m in TOKEN.finditer(text):
        raw = m.group(0)
        between = text[prev_end:m.start()]
        toks = _words(raw)
        if not toks:
            continue
        tok = toks[0]
        period = text[m.end():m.end() + 1] == "."
        new_part = False
        if prev_tok is not None:
            if re.search(r":|;|\||=|/|–|—|\s-\s|\s-$|^-\s", between):
                new_part = True
            elif re.search(r"\.\s", between + " ") and "." in between and (prev_tok not in abbr_tok or len(prev_tok) == 1):
                new_part = len(prev_tok) > 1 or prev_tok in "abcdefghijklmnopqrstuvwxyz"
        out.append((tok, period, new_part, raw))
        prev_end, prev_tok = m.end(), tok
    # drop stop words and a lone possessive s, keep flags of the next kept token
    kept, carry = [], False
    single = [len(o[3]) == 1 and o[3].isupper() for o in out]
    mixed = any(c.islower() for c in text)
    for i, (tok, period, new_part, raw) in enumerate(out):
        # a capital single letter at the end or beside another (Physical Review A; U S A) is a word, not a stop word
        letter = single[i] and (i == len(out) - 1 or (i > 0 and single[i - 1]) or (i + 1 < len(out) and single[i + 1]))
        acronym = mixed and len(raw) >= 2 and raw.isupper() and tok not in MEDIUM     # not 'AIN Journal EN
        if (tok in STOP or tok == "s") and not letter and not acronym:
            carry = carry or new_part
            continue
        kept.append((tok, period, new_part or carry, raw))
        carry = False
    return kept, abbr_tok, words


def _parse(s):
    text, why = _clean(s)
    quals = []
    while True:                                                    # trailing parentheticals: qualifiers
        m = re.search(r"\s*[(\[]([^()\[\]]*)[)\]]\s*\.?$", text)
        if not m or not re.search(r"\w", text[:m.start()]):
            break
        quals.insert(0, m.group(1).strip())
        text = text[:m.start()].strip(" ,;:")
    lead = None
    m = re.match(r"^([A-Z][A-Z0-9&-]{1,11})\s*[:\-–—]\s+(?=\w)", text)   # 'PRACS: Revista ...'
    if m and any(c.islower() for c in text[m.end():]):
        lead = m.group(1)
    kept, abbr_tok, words = _tok_info(re.sub(r"(?<![\w-])([A-Za-z])-(?=[A-Za-z]{2})", r"\1", text))   # E-health
    toks = [k[0] for k in kept]
    short = [bool(p or len(t) == 1 or t in abbr_tok or t not in words) for t, p, _, _ in kept]
    style_abbr = sum(short) * 2 >= max(1, len(kept))       # printed in abbreviated style: any word may be cut short
    abbr = [x or style_abbr for x in short]
    bounds = {i for i, k in enumerate(kept) if k[2] and i > 0}
    eq = None
    m = re.search(r"\s[=|]\s", text)
    if m:
        eq = len(_tok_info(text[:m.start()])[0])
        eq = eq if 0 < eq < len(toks) else None
    return Parsed(text, toks, abbr, bounds, quals, lead, _script(text), eq), why


def _damerau1(x, y):
    if abs(len(x) - len(y)) > 1:
        return False
    if len(x) == len(y):
        d = [i for i in range(len(x)) if x[i] != y[i]]
        return len(d) == 1 or (len(d) == 2 and d[1] == d[0] + 1 and x[d[0]] == y[d[1]] and x[d[1]] == y[d[0]])
    a, b = (x, y) if len(x) < len(y) else (y, x)
    return any(b[:i] + b[i + 1:] == a for i in range(len(b)))


def _subseq(s, w):
    it = iter(w)
    return all(c in it for c in s)


def _abbr(s, w):
    """s is an abbreviation of the word w (ISO 4 style)"""
    if s == w or not s.isalpha() or not w.isalpha() or s[0] != w[0] or len(s) >= len(w):
        return False
    one, contract, _, _ = _tables()
    if len(s) == 1:
        return w in one.get(s, ()) or w in ONE_HAND.get(s, ())
    if w.startswith(s) or w in contract.get(s, ()):
        return True
    return len(s) >= 4 and s[-1] == w[-1] and _subseq(s, w)


def _umlaut(x):
    return x.replace("ae", "a").replace("oe", "o").replace("ue", "u")


def _tok_match(x, y, xa, ya):
    if x == y:
        return "same"
    if x.isdigit() or y.isdigit():
        r = _roman(y) if x.isdigit() else _roman(x)
        return "roman numeral" if r is not None and r == int(x if x.isdigit() else y) else None
    if (xa and _abbr(x, y)) or (ya and _abbr(y, x)):
        return "abbreviations"
    if min(len(x), len(y)) >= 4:
        for u, v in ((x, y), (y, x)):
            if v in (u + "s", u + "es") or (u.endswith("y") and v == u[:-1] + "ies"):
                return "singular / plural"
    if len(x) > 3 and _umlaut(x) == _umlaut(y):
        return "umlaut spelling"
    if len(x) >= 8 and len(y) >= 8 and x[0] == y[0] and _damerau1(x, y):
        return "one-letter slip"
    return None


def _align(A, B, aa, ab):
    """every token of A pairs with every token of B in order (abbreviations, words run together): set of kinds or None"""
    n, m = len(A), len(B)
    if not n or not m or n > 40 or m > 40:
        return None if (n or m) else frozenset()

    @functools.lru_cache(maxsize=None)
    def go(i, j):
        if i == n and j == m:
            return frozenset()
        if i == n or j == m:
            return None
        if A[i] in SECTION_WORDS and i + 1 < n:                 # 'Part A' / 'A' (ISO 4 drops Part, Section)
            r = go(i + 1, j)
            if r is not None:
                return r | {"section word dropped"}
        if B[j] in SECTION_WORDS and j + 1 < m:
            r = go(i, j + 1)
            if r is not None:
                return r | {"section word dropped"}
        k = _tok_match(A[i], B[j], aa[i], ab[j])
        if k is not None:
            r = go(i + 1, j + 1)
            if r is not None:
                return r | ({k} - {"same"})
        for w in (2, 3):                       # Bio Medical / Biomedical; neuro-ophthalmology / Neuroophthalmol
            # an abbreviation of joined words must reach into the second word (not Bolesti / Bolesti i Tuberkuloza)
            if j + w <= m and len(A[i]) > len(B[j]) and _tok_match(A[i], "".join(B[j:j + w]), aa[i], False) is not None:
                r = go(i + 1, j + w)
                if r is not None:
                    return r | {"words run together"}
            if i + w <= n and len(B[j]) > len(A[i]) and _tok_match("".join(A[i:i + w]), B[j], False, ab[j]) is not None:
                r = go(i + w, j + 1)
                if r is not None:
                    return r | {"words run together"}
        return None
    return go(0, 0)


@functools.lru_cache(maxsize=1)
def _place_words():
    """folded words of cities, regions and countries (compare_aff's ROR / GeoNames table, CC0)"""
    out = set()
    for r in csv.DictReader(open(os.path.join(DATA, "aff_places.tsv"), encoding="utf-8"), delimiter="\t"):
        out.update(_words(r["name"]))
    return out - STOP


@functools.lru_cache(maxsize=1)
def _places_by_letter():
    out = collections.defaultdict(list)
    for w in _place_words():
        out[w[:1]].append(w)
    return out


@functools.lru_cache(maxsize=1 << 16)
def _is_place_word(w):
    return w in _place_words() or (len(w) >= 3 and any(_abbr(w, p) for p in _places_by_letter().get(w[:1], ())))


@functools.lru_cache(maxsize=1 << 16)
def _qual_kind(q):
    ws = _words(q)
    if not ws:
        return "empty"
    if all(w in MEDIUM for w in ws):
        return "medium"
    if re.fullmatch(r"(?:1[5-9]|20)\d\d", q.strip()):
        return "year"
    content = [w for w in ws if w not in STOP and not w.isdigit()]
    if content and all(w in MEDIUM or _is_place_word(w) for w in content):
        return "place"                                       # (Lahore), (London, England : 1955), (Berl), (Rockville)
    if set(ws) & SECTION_WORDS or re.search(r"[\u3000-\u9fff\uff00-\uffef]", q) and len(q.strip()) <= 3:
        return "section"                                     # (Suppl), (Proceedings), (下), (A版)
    q2 = " ".join(w for w in q.split() if fold(w) not in TYPE_WORDS)
    if re.fullmatch(r"[A-Z][A-Z0-9&-]{1,11}", q2.strip()):
        return "acronym"                                       # (JMP), (J-P3K), (TAY Journal)
    return "other"


def _initials(toks):
    return "".join(t[0] for t in toks if t)


def _variants(p):
    """(tokens, may-abbreviate flags, reasons) for p as printed and with optional parts dropped"""
    base = (p.toks, p.abbr, set())
    out = [base]
    if p.lead and p.toks and p.toks[0] == _words(p.lead)[0] and len(p.toks) > 1:
        out.append((p.toks[1:], p.abbr[1:], {"acronym added or dropped"}))
    one, contract, abbr_tok, counts = _tables()
    ws = _words(p.text)
    for keep in (slice(1, None), slice(None, -1)):
        t = p.toks[keep]
        dropped = p.toks[0] if keep.start == 1 else p.toks[-1]
        if keep.stop == -1 and len(p.toks) - 1 in p.bounds:
            continue                                     # 'Storia di Venezia : Rivista'
        if keep.start == 1 and len(ws) > 1 and ws[1] in STOP:
            continue                                     # 'Journal of Geo-sciences' is not 'Geosciences'
        # a leading 'Revista' / 'Jurnal' (not 'Journal of') before 2+ words; elsewhere only before a brand word or 4+ words
        lead2 = keep.start == 1 and len(t) >= 2
        if (dropped in GENERIC_TYPE and t and not _generic_toks(t)
                and (lead2 or len(t) >= 4 or any(counts.get(w, 0) < BRAND_RARE and not w.isdigit() for w in t))):
            out.append((t, p.abbr[keep], {"generic 'Journal' / 'Revista' added or dropped"}))
    if p.eq:
        out.append((p.toks[:p.eq], p.abbr[:p.eq], {"parallel title added or dropped"}))
        out.append((p.toks[p.eq:], p.abbr[p.eq:], {"parallel title added or dropped"}))
    acr = [i for i, t in enumerate(p.toks) if i > 0 and i == len(p.toks) - 1 and len(t) >= 2
           and t == _initials(p.toks[:i])]
    for i in acr:
        out.append((p.toks[:i], p.abbr[:i], {"acronym added or dropped"}))
    k = len(p.toks)
    while k > 0 and len(p.toks[k - 1]) == 1:
        k -= 1
    if 2 <= len(p.toks) - k < k and "".join(p.toks[k:]) == _initials([t for t in p.toks[:k] if t not in TYPE_WORDS]):
        out.append((p.toks[:k], p.abbr[:k], {"acronym added or dropped"}))
    if set(p.toks) & EVENT_WORDS:            # a conference: its organiser's acronym (IEEE, SPE) and 'proceedings'
        for toks, ab, why in list(out):
            if len(toks) > 2 and re.match(r"^[A-Z][A-Z&]{1,5}\s+\w", p.text) and toks[0] == _words(p.text)[0]:
                out.append((toks[1:], ab[1:], why | {"organiser acronym added or dropped"}))
        for toks, ab, why in list(out):
            keep = [i for i, t in enumerate(toks) if t not in ("proceedings", "proc")]
            if 0 < len(keep) < len(toks):
                out.append(([toks[i] for i in keep], [ab[i] for i in keep], why | {"'proceedings' added or dropped"}))
    return out


def _qual_reasons(pa, pb):
    """(ok, reasons) for the two sides' trailing qualifiers"""
    qa = [q for q in pa.quals if _qual_kind(q) not in ("medium", "empty")]
    qb = [q for q in pb.quals if _qual_kind(q) not in ("medium", "empty")]
    why = set()
    if len(qa) != len(pa.quals) or len(qb) != len(pb.quals):
        why.add("medium qualifier ((Print), (Online))")
    if not qa or not qb:
        if qa or qb:
            k = {_qual_kind(q) for q in qa + qb}
            if "section" in k or "proceedings" in _words(" ".join(qa + qb)):
                return "RELATED", {"section qualifier on one side only"}
            if k <= {"acronym"}:
                why.add("acronym added or dropped")
            elif k <= {"acronym", "place", "year"}:
                why.add("place or year qualifier on one side only")
            else:
                return "SUBTITLE", why | {"qualifier on one side only (a section or an issuing body)"}
        return True, why
    ka, kb = [_key(q) for q in qa], [_key(q) for q in qb]
    if ka == kb:
        return True, why
    wa, wb = [w for w in _words(" ".join(qa)) if w not in STOP], [w for w in _words(" ".join(qb)) if w not in STOP]
    short, long_ = (wa, wb) if len(wa) <= len(wb) else (wb, wa)
    if short and all(any(x == y or _abbr(x, y) for y in long_) for x in short):   # (Lond) / (London, England : 1955)
        return True, why | {"qualifier printed in more or less detail"}
    return False, why


def _section_tail(toks):
    """(stem, section id) when the title ends in a section / series / part marker: Physical Review B, ... Series A"""
    if len(toks) >= 2 and toks[-2] in SECTION_WORDS:
        return toks[:-2], toks[-1]
    if len(toks) >= 2 and toks[-1] in SECTION_WORDS:
        return toks[:-1], toks[-1]
    if len(toks) >= 2 and (len(toks[-1]) == 1 or ROMAN.match(toks[-1])) and toks[-1].isalpha():
        return toks[:-1], toks[-1]
    return toks, None


_WARNED = False


def compare_journal(a, b, registry=None):
    """registry (optional, family 2): load_registry(path). Two names that are known titles of one source (display
    name, alternate title, NLM title or abbreviation, a merged duplicate's name) become EXACT with the reason
    'known titles of one source (registry)': same journal, not always the same printed name (translations, former
    titles). Only names that strings alone call SUBTITLE, RELATED or DIFFERENT are looked up."""
    global _WARNED
    if not _WARNED:
        _WARNED = True
        warnings.warn("compare_journal is deprecated (oxjob #3511, 16 Dec 2026): for AER compare the works' source ids "
                      "(oxjob #3216 FEATURES.md #17)", DeprecationWarning, stacklevel=2)
    level, reasons = _level(a, b)
    if registry is not None and level in ("SUBTITLE", "RELATED", "DIFFERENT"):
        ka, kb = registry_key(a), registry_key(b)
        ia, ib = registry.get(ka), registry.get(kb)
        # one key says nothing: both names fold to it, so the registry would only repeat the key (and / for)
        if ka != kb and ia and ib and ia & ib and min(len(ia), len(ib)) <= REGISTRY_MAX:
            return JournalResult("EXACT", None, sorted(set(reasons) | {"known titles of one source (registry)"}))
    return JournalResult(level, None, reasons)


REGISTRY_MAX = 3     # a name the registry gives to more than 3 sources on both sides is no evidence


def registry_key(name):
    """compare_journal's tokens of a name, as build/journal_registry.py keys its table ('' for no name)"""
    p, _ = _parse(name or "")
    return "" if _generic(p) else " ".join(p.toks)


@functools.lru_cache(maxsize=4)
def load_registry(path):
    """{name key: frozenset of source ids} from build/journal_registry.py's .tsv.gz"""
    import gzip
    out = {}
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            k, ids = line.rstrip("\n").split("\t")
            out[k] = frozenset(ids.split(","))
    return out


def _content2(s):
    return [w for w in _words(s) if w not in STOP]


def _conj_swap(a, b):
    """'Theology of Mission' / 'Theology and Mission': same content words, but 'and' on one side where the other has
    'of' / 'for' / 'in' (stop words alone tell the two titles apart)"""
    def gaps(s):
        ws = _words(re.sub(r"[&+]", " and ", _clean(s)[0]))
        out, cur, content = [], set(), []
        for w in ws:
            if w in STOP:
                cur.add(w)
            else:
                if content:
                    out.append(cur)
                content.append(w[:-3] + "y" if w.endswith("ies") and len(w) > 5 else w[:-1] if w.endswith("s") and len(w) > 4 else w)
                cur = set()
        return content, out
    ca, ga = gaps(a)
    cb, gb = gaps(b)
    if ca != cb or len(ca) < 2:
        return False
    return any(x and y and bool(x & CONJ) != bool(y & CONJ) for x, y in zip(ga, gb))


def _level(a, b):
    level, why = _level1(a, b)
    if level == "EXACT":
        if "identical" not in why and _conj_swap(a, b):
            return "DIFFERENT", ["'and' on one side where the other has 'of' / 'for'"]
        return level, why
    if level == "NO_NAME":
        return level, why
    for x, y in ((a, b), (b, a)):        # two names printed with '/': 'Ciência Agronômica/Revista ciência agronômica'
        parts = re.split(r"\s*/\s*", x or "")
        if len(parts) >= 2 and all(len(_content2(q)) >= 2 for q in parts):
            for q in parts:
                lv, w = _level1(q, y)
                if lv == "EXACT":
                    return lv, sorted(set(w) | {"one of two names printed with '/'"})
    da, db = (re.sub(r"[(\[]([^()\[\]\d]*[^\W\d_][^()\[\]\d]*)[)\]]", r" \1 ", s or "") for s in (a, b))
    if (da, db) != (a, b):                # words in brackets that are part of the title: '... (بهبود و تحول)'
        lv, w = _level1(da, db)
        if lv == "EXACT":
            return lv, sorted(set(w) | {"words in brackets read as part of the title"})
    return level, why


def _level1(a, b):
    if (a or "") == (b or "") and a:
        pa, _ = _parse(a)
        return ("EXACT", ["identical"]) if pa.toks and not _generic(pa) else ("NO_NAME", ["no journal name"])
    pa, wa = _parse(a)
    pb, wb = _parse(b)
    noise = sorted(set(wa) | set(wb))
    if _generic(pa) or _generic(pb):
        return "NO_NAME", ["no journal name"] + noise
    if _key(pa.text) == _key(pb.text) and not pa.quals and not pb.quals:
        return "EXACT", ["punctuation, case or spacing"] + noise
    q_ok, q_why = _qual_reasons(pa, pb)
    best = None
    for ta, fa, ra in _variants(pa):
        for tb, fb, rb in _variants(pb):
            k = _align(ta, tb, fa, fb)
            if k is not None and "singular / plural" in k and min(len(ta), len(tb)) < 3:
                k = None                                          # Cell / Cells: two journals
            if k is not None:
                why = set(k) | ra | rb
                if best is None or len(why) < len(best):
                    best = why
    if best is not None:
        if q_ok in ("SUBTITLE", "RELATED"):
            return q_ok, sorted(q_why | best) + noise
        if not q_ok:
            return "DIFFERENT", ["same title, other place or start year"] + noise
        return "EXACT", sorted(best | q_why | set(noise)) if best | q_why else ["stop words, punctuation or case"] + noise
    # one is the other plus a subtitle, or both share a main title
    sub = _subtitle(pa, pb) or _subtitle(pb, pa)
    if sub:
        return sub[0], sub[1] + noise
    sa, ia = _section_tail(pa.toks)
    sb, ib = _section_tail(pb.toks)
    if (ia or ib) and ia != ib and sa and sb and _align(sa, sb, pa.abbr[:len(sa)], pb.abbr[:len(sb)]) is not None:
        return "RELATED", ["other section or series"] + noise
    fam = _brand_family(pa, pb)
    if fam:
        return fam[0], fam[1] + noise
    if pa.script != pb.script:
        return "DIFFERENT", ["names in two scripts (translations need the registry tables)"] + noise
    return "DIFFERENT", noise


def _brand_family(pa, pb):
    """both names are one brand word(s) followed by a type word and different words: a family of journals"""
    def split(p):
        ws = _words(p.text)
        for k, w in enumerate(ws):
            if w in GENERIC_TYPE and k + 1 < len(ws) and ws[k + 1] in STOP:
                return None, None                          # 'Baltic Journal of X' / '... of Y': two journals
            if w in GENERIC_TYPE:
                break
        for i, t in enumerate(p.toks):
            if t in GENERIC_TYPE:
                return (p.toks[:i], p.toks[i + 1:]) if i >= 1 else (None, None)
        return None, None
    (ma, ra), (mb, rb) = split(pa), split(pb)
    if not ma or not mb or not ra or not rb or ra == rb:
        return False
    counts = _tables()[3]
    rare = any(counts.get(w, 0) < WORD_COMMON and not w.isdigit() for w in ma)
    if not rare or any(_is_place_word(w) for w in ma) or _align(ma, mb, pa.abbr[:len(ma)], pb.abbr[:len(mb)]) is None:
        return None
    near = _near(ra, rb, pa.abbr[len(ma) + 1:], pb.abbr[len(mb) + 1:])
    if near is not None:
        return "EXACT", sorted(near)
    return "RELATED", ["same main title, different subtitles (no separator printed)"]


def _generic(p):
    return _generic_toks(p.toks)


def _generic_toks(toks):
    return not toks or all(t in GENERIC or t.isdigit() for t in toks)


def _near(A, B, fa, fb):
    """A and B align once one word, or a trailing run of place words, is taken out of the longer (both 2+ words)"""
    if len(A) < len(B):
        A, B, fa, fb = B, A, fb, fa
    if len(B) < 2 or len(A) - len(B) > 3:
        return None
    if len(A) - len(B) == 1:
        for k in range(len(A)):
            if A[k] in SECTION_WORDS or A[k].isdigit() or len(A[k]) == 1:
                continue
            r = _align(A[:k] + A[k + 1:], B, fa[:k] + fa[k + 1:], fb)
            if r is not None:
                return r | {"a word added or dropped in the subtitle"}
    n = len(B)
    if all(_is_place_word(w) for w in A[n:]):
        r = _align(A[:n], B, fa[:n], fb)
        if r is not None:
            return r | {"place added to the subtitle"}
    return None


def _subtitle(pa, pb):
    """pa's title (all of it, or its main part) is pb's main part: SUBTITLE, or RELATED when the rest names a section"""
    cands = [(pa.toks, pa.abbr, False)] + [(pa.toks[:j], pa.abbr[:j], True) for j in sorted(pa.bounds)]
    for ta, fa, a_sub in cands:                 # all of pa first: '高知論叢. 社会科学' / '高知論叢 : 社会科学 : Kochi ...'
        for i in sorted(pb.bounds):
            main_b = pb.toks[:i]
            rest = pb.toks[i:]
            if _align(ta, main_b, fa, pb.abbr[:i]) is None:
                continue
            rest_a = pa.toks[len(ta):]
            if set(rest) & SECTION_WORDS or (len(rest) == 1 and (len(rest[0]) == 1 or ROMAN.match(rest[0]))):
                return "RELATED", ["other section or series"]
            if a_sub:
                if _generic_toks(main_b) or (set(main_b) & ORG_WORDS and not set(main_b) & (TYPE_WORDS | TITLE_WORDS)):
                    return "DIFFERENT", ["shared prefix is a university, a press or a volume number"]
                if set(main_b + rest + rest_a) & EVENT_WORDS:   # editions of one conference (Nick, 16 Dec: EXACT)
                    ea, eb = ([t for t in r if not (t.isdigit() or ROMAN.match(t) or _is_place_word(t))] for r in (rest_a, rest))
                    if ea == eb:
                        return "EXACT", ["conference edition (year / ordinal / place) dropped"]
                if set(rest_a) & SECTION_WORDS or (len(rest_a) == 1 and len(rest_a[0]) == 1):
                    return "RELATED", ["other section or series"]
                near = _near(rest_a, rest, pa.abbr[len(ta):], pb.abbr[i:])
                if near is not None:
                    return "EXACT", sorted(near)
                return "RELATED", ["same main title, different subtitles (sections of one title)"]
            return "SUBTITLE", ["subtitle added or dropped"]
    # no separator printed (registry names lost their colons, #3431): 'Sainsmat' / 'Sainsmat Jurnal Ilmiah ...'
    n = len(pa.toks)
    if 0 < n < len(pb.toks) and _align(pa.toks, pb.toks[:n], pa.abbr, pb.abbr[:n]) is not None:
        rest = pb.toks[n:]
        if set(rest) & SECTION_WORDS:
            return "RELATED", ["other section or series"]
        if rest[0] in TYPE_WORDS and len(rest) >= 2:
            return "SUBTITLE", ["subtitle added or dropped (no separator printed)"]
    return None
