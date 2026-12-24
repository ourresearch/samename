"""#2597's name rules, as live in the nightly rebind since 1 Dec 2026 (oxjob #2597, ported here by #2844).

- fold: the rebind's per-letter accent fold, plus the fold-gap rows FD01 / FD02 (ı ł ß æ ...).
- same_name(a, b): two given-name tokens are the same name when their folds are equal or when one romanization family
  (cyrillic, turkic, umlaut, japanese, korean, wade_giles, greek, arabic, spelling ...) gives them the same key;
  families never chain. Guard first: two different valid pinyin tokens (1-2 syllables) are different names.
- is_variant(a, b): the given-name variant table (nicknames list + Wikidata P460, seen for one ORCID, judged).
- likely_typo(a, b): one Damerau edit apart, 4+ letters, not both pinyin, the rarer spelling used by <= 1% as many
  printed names as the other and by <= 2,000 (counts: data/name_token_freq.tsv.gz).
Tables: data/translit_swaps.csv (#2597 transliteration_swaps / swap_table, 119 rows with sources and evidence),
data/given_name_variants.csv (1,063 v1 pairs). The pinyin guard uses #2597's full syllable list (common + rare files),
not samename.text.is_pinyin's 393-syllable list, so it gives the live rule's answers.
"""
import csv
import functools
import gzip
import os
import re

from .text import DATA, SortedTable

ACC_FROM = "áàäâãåéèëêíìïîóòöôõøúùüûñçýćčšžłőűăşţșțđ"          # #1893 rebind_ladder.py, as live
ACC_TO = "aaaaaaeeeeiiiioooooouuuuncyccszlouastst" + "d"
_ACC = str.maketrans(ACC_FROM, ACC_TO)
PINYIN_RAW = re.compile(r"^[a-zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜü]+$")
JA_SHAPE = re.compile(r"^(?:(?:[kgsztdnhbpmrfjyw]|sh|ch|ts|[kgnhbpmrstzd]y)?[aeiou]|n|m(?=[bmp])|h(?![aeiou])"
                      r"|([kstp])(?=\1)|t(?=ch))+$")


@functools.lru_cache(maxsize=1 << 14)       # per-token functions are pure: cached (speed only, same answers)
def fold(t):
    """the rebind's fold for one token: lowercase, its accent table, non-letters dropped"""
    return re.sub(r"[^\w]|[\d_]", "", (t or "").lower().translate(_ACC))


@functools.lru_cache(None)
def _table():
    return list(csv.DictReader(open(os.path.join(DATA, "translit_swaps.csv"), encoding="utf-8")))


@functools.lru_cache(None)
def _foldmaps():
    one, multi = {}, []
    for r in _table():
        if r["kind"] == "foldmap":
            one.update(str.maketrans(r["pattern"], r["replacement"]))
        elif r["kind"] == "foldmulti":
            multi += list(zip(r["pattern"].split(), r["replacement"].split()))
    return one, multi


@functools.lru_cache(maxsize=1 << 14)
def fold_ext(t):
    one, multi = _foldmaps()
    t = (t or "").lower()
    for a, b in multi:
        t = t.replace(a, b)
    return fold(t.translate(one))


@functools.lru_cache(None)
def _pinyin_re():
    syl = set()
    for fn in ("pinyin_syllables.txt", "pinyin_syllables_rare.txt"):
        syl |= set(open(os.path.join(DATA, fn), encoding="utf-8").read().split())
    alt = "|".join(sorted(syl, key=lambda s: (-len(s), s)))
    alt2 = "|".join(sorted((x for x in syl if x[0] not in "aeiouv"), key=lambda s: (-len(s), s)))
    return re.compile(f"^(?:{alt})(?:{alt2})?$")


def is_pinyin(f):
    return bool(_pinyin_re().match(f))


def both_pinyin(a, b):
    fa, fb = fold_ext(a), fold_ext(b)
    return (is_pinyin(fa) and is_pinyin(fb) and PINYIN_RAW.match((a or "").lower())
            and PINYIN_RAW.match((b or "").lower()))


@functools.lru_cache(None)
def rules(statuses=("v1",)):
    fam = {}
    for r in _table():
        if r["status"] not in statuses or r["kind"] not in ("premap", "rewrite"):
            continue
        pre, rw = fam.setdefault(r["family"], ([], []))
        if r["kind"] == "premap":
            pre.append((r["pattern"], r["replacement"]))
        else:
            rep = re.sub(r"\$(\d)", r"\\g<\1>", r["replacement"])
            rw.append((re.compile(r["pattern"]), rep, r["rule_id"]))
    return fam


def family_key(token, family, statuses=("v1",), trace=None):
    t, rids = _family_key(token or "", family, tuple(statuses))
    if trace is not None:
        trace.extend(rids)
    return t


@functools.lru_cache(maxsize=1 << 14)
def _family_key(token, family, statuses):
    """(key, rule ids that changed it, in order): family_key's work, cached per token"""
    pre, rw = rules(statuses)[family]
    t, rids = token.lower(), []
    for a, b in pre:
        t = t.replace(a, b)
    t = fold_ext(t)
    for pat, rep, rid in rw:
        t2 = pat.sub(rep, t)
        if t2 != t:
            rids.append(rid)
        t = t2
    return t, tuple(rids)


def same_name(a, b, statuses=("v1",), trace=None):
    """(bool, how): how is 'fold', 'fold_gap', 'pinyin_guard', a family name, 'empty' or 'none'"""
    if trace is None:
        return _same_name_cached(a, b, tuple(statuses))
    return _same_name(a, b, statuses, trace)


@functools.lru_cache(maxsize=1 << 14)
def _same_name_cached(a, b, statuses):
    return _same_name(a, b, statuses, None)


def _same_name(a, b, statuses=("v1",), trace=None):
    """(bool, how): how is 'fold', 'fold_gap', 'pinyin_guard', a family name, 'empty' or 'none'"""
    if fold(a) == fold(b) and fold(a):
        return True, "fold"
    fa, fb = fold_ext(a), fold_ext(b)
    if not fa or not fb:
        return False, "empty"
    if fa == fb:
        return True, "fold_gap"
    if both_pinyin(a, b):
        return False, "pinyin_guard"
    for family in rules(statuses):
        if family == "fold":
            continue
        if family == "japanese" and not (JA_SHAPE.match(fa) and JA_SHAPE.match(fb)):
            continue
        tr = []
        if family_key(a, family, statuses, tr) == family_key(b, family, statuses, tr):
            if trace is not None:
                trace.extend(sorted(set(tr)))
            return True, family
    return False, "none"


@functools.lru_cache(None)
def _freq_full():
    """token -> "n_names<tab>n_given<tab>n_last" from data/name_token_freq.tsv.gz (tokens used by 10+ printed names)"""
    path = os.path.join(DATA, "name_token_freq.tsv.gz")
    if not os.path.exists(path):
        return {}
    return SortedTable(gzip.open(path).read(), header=True)      # 40 MB; as dicts of tuples it took 390 MB (#3973)


class _Freq:
    """token -> number of printed names, read from _freq_full()"""
    def __bool__(self):
        return bool(_freq_full())

    def get(self, token, default=None):
        v = _freq_full().get(token)
        return default if v is None else int(v.split("\t", 1)[0])


_FREQ = _Freq()


def _freq():
    return _FREQ


def surname_share(token):
    """share of the printed names using this folded token that use it as a surname (None: under 10 names, unknown)"""
    v = _freq_full().get(fold_ext(token))
    if not v:
        return None
    _, given, last = (int(x or 0) for x in v.split("\t"))
    return last / (given + last) if given + last else None


ABSENT = 9    # tokens missing from the shipped table are used by fewer than 10 printed names


def _damerau1(a, b):
    """True if a and b are at most one Damerau edit apart (insert, delete, substitute, adjacent swap)"""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        d = [i for i in range(la) if a[i] != b[i]]
        return len(d) == 1 or (len(d) == 2 and d[1] == d[0] + 1 and a[d[0]] == b[d[1]] and a[d[1]] == b[d[0]])
    if la > lb:
        a, b = b, a
    i = next((k for k in range(len(a)) if a[k] != b[k]), len(a))
    return a[i:] == b[i + 1:]


def likely_typo(a, b, ratio=0.01, max_lo=2000):
    fa, fb = fold_ext(a), fold_ext(b)
    if fa == fb or min(len(fa), len(fb)) < 4 or not _damerau1(fa, fb) or both_pinyin(a, b):
        return False
    fr = _freq()
    if not fr:
        return False
    na, nb = fr.get(fa, ABSENT), fr.get(fb, ABSENT)
    lo, hi = min(na, nb), max(na, nb)
    return hi > ABSENT and lo <= ratio * hi and lo <= max_lo


@functools.lru_cache(None)
def _variants():
    out = set()
    for r in csv.DictReader(open(os.path.join(DATA, "given_name_variants.csv"), encoding="utf-8")):
        out.add((r["name_a"], r["name_b"])); out.add((r["name_b"], r["name_a"]))
    return out


def is_variant(a, b):
    return (fold_ext(a), fold_ext(b)) in _variants()


CHAIN_SKIP = ("fold", "japanese", "korean", "cyrillic_script", "wade_giles")   # Korean + Cyrillic merges Jeong / Young; arabic ch->sh + Wade-Giles shih->shi merges Chih / Chi (two syllables)


@functools.lru_cache(maxsize=1 << 14)
def same_name_chain(a, b, statuses=("v1",)):
    """two romanization families in a row (oxjob #3500): 'f1+f2' if a and b get one key from family f1 then f2
    (Arcady / Arkadiy: spelling c -> k, then Cyrillic iy -> y), else None. The pinyin guard holds."""
    fa, fb = fold_ext(a), fold_ext(b)
    if both_pinyin(a, b) or min(len(fa), len(fb)) < 3 or not (re.search("[aeiouy]", fa) and re.search("[aeiouy]", fb)):
        return None                                   # glued initials (Kh / KhKh) are no given name
    fams = [f for f in rules(statuses) if f not in CHAIN_SKIP]
    for f1 in fams:
        ka, kb = family_key(a, f1, statuses), family_key(b, f1, statuses)
        for f2 in fams:
            if f2 == f1 or (f2 == "spelling" and (ka.count("c") > fa.count("c") or kb.count("c") > fb.count("c"))):
                continue                              # ts -> c (Cyrillic) then c -> k (spelling) would make ts = k
            if family_key(ka, f2, statuses) == family_key(kb, f2, statuses):
                return f"{f1}+{f2}"
    return None
