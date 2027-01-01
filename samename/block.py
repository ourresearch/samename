"""Compiled samename for billions of pairs (oxjob #3972): the first filter over all seat pairs.

    from samename.block import Names
    nm = Names(list_of_distinct_names)        # ~50 us a name plus ~50 us a candidate word pair, once
    out = nm.pairs(i, j)                      # ~100-600 ns a pair; uint8 [n, 8]: class, same words, close words, initials,
                                              # left over on side a / b, first given parts agree, rarity of the agreeing given name
    CLASSES[out[k, 0]]

Same rules as compare() plus samename/near.py, split in two: how two different WORDS relate (samename's own word rules, all
its tables, Chinese / Japanese / Korean readings) is worked out once per word pair and stored; how two NAMES line up is
block.c. Classes, strongest first: FULL (surname and a full given name agree, nothing clashes), INI2 (surname and two or
more initials), INI1 (one initial printed on both sides: J. Smith / J. Smith), INI1P (one initial against more: J. Smith /
John A. Smith), SUR (no given name on one side), then the near misses of near.py: typo, middle, extra, pinyin, surname;
none = two names. It is a filter, not compare(): it accepts a little more, and parity is measured, not guaranteed."""
import collections, csv, ctypes as ct, hashlib, itertools, os, re, subprocess, tempfile
import numpy as np
import samename as sn
from . import han, japanese, near, swaps
from .text import DATA, fold

CLASSES = ["none", "FULL", "INI2", "INI1", "INI1P", "SUR", "typo", "middle", "extra", "pinyin", "surname"]
MT = 8
CJK = re.compile("[\u3005\u3006\u30f6\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff\uac00-\ud7a3]")
LET = {c: i for i, c in enumerate("abcdefghijklmnopqrstuvwxyz")}
CAP = 400                                              # readings listed for one Chinese / Japanese / Korean word


def _latin_row(name, force=False):
    tok = han._FORCE_CAPS.set(True) if force else None
    try:
        o = [(t, int(i)) for t, i in sn._ordered(name) if t]
    finally:
        if tok is not None:
            han._FORCE_CAPS.reset(tok)
    n = len(o)
    return [(t, 2 if not i and t in near.SMALL and 0 < k < n - 1 else i) for k, (t, i) in enumerate(o)][:MT]


def rows(name):
    """the ways to read a printed name: [(parts, surname place)]; parts = [(word, 0 word / 1 initial / 2 particle)],
    surname place 0 last, 1 first (before a comma), 2 either"""
    n = sn._once(sn._clean(name or "").strip())
    sc = sn._script(n)
    if sc in ("han", "kana", "hangul"):
        parts = [p for p in re.split(r"[\s,、・，]+", han.unify(n)) if CJK.search(p)]
        parts = ["".join(CJK.findall(p)) for p in parts]
        if len(parts) >= 2:
            return [([(p, 0) for p in parts[:MT]], 2)]
        s = parts[0] if parts else ""
        if len(s) < 2 or len(s) > 8:
            return [([(s, 0)], 2)] if s else []
        cut = (1,) if len(s) == 2 or sc == "hangul" and len(s) == 3 else (1, 2) if len(s) <= 4 else (2, 3)
        return [([(s[:c], 0), (s[c:], 0)], 1) for c in cut]
    c = int("," in n)
    lat = [n]
    if sc != "latin":
        lat = [sn._to_latin(n)]
        if re.search("[ГгЎўІіЇїЄє]", n):               # Г is G in Russian romanization, H in Ukrainian
            lat.append(sn._to_latin(n.translate(str.maketrans("Гг", "Хх"))).replace("Kh", "H").replace("kh", "h"))
    elif CJK.search(n):                                # 单际国 Shan Jiguo: the Latin part, and the characters
        lat = [CJK.sub(" ", n)]
    out = [(_latin_row(x), c) for x in lat]
    if sc == "latin" and han.caps_initial_tokens(n):   # CE Cooke: capitals as initials, the second reading
        out.append((_latin_row(n, True), c))
    if sc == "latin" and re.search("[a-z]", n):        # WA Saka: capitals that are also a syllable, beside a word that is not
        w = [t for t, i in out[0][0] if not i]
        up = [t for t in re.findall(r"(?<![\w.])[A-Z]{2,3}(?![\w.])", n) if t.lower() in w]
        if up and not any(swaps.is_pinyin(t) and re.fullmatch("[^aeiou]*[aeiou]+(ng?)?", t) for t in w if t.upper() not in up):
            out.append((_latin_row(re.sub(r"(?<![\w.])[A-Z]{2,3}(?![\w.])", lambda m: ". ".join(m[0]) + ".", n)), c))
    return [r for i, r in enumerate(out) if r[0] and r not in out[:i]][:4]


def _cjk_readings(w):
    """(Latin spellings, Japanese keys) a Chinese / Japanese / Korean word can have; first letters come from them too"""
    out, kj = set(), set()
    for system in (("korean",) if han.HANGUL.search(w) else han.SYSTEMS + ("korean",)):
        per = [sorted(han.spellings(ch, system)) for ch in w]
        if all(per) and len(w) <= 4:
            out |= {"".join(x) for x in itertools.islice(itertools.product(*per), CAP)}
    if not han.HANGUL.search(w) and len(w) <= 6:
        kj = set(japanese.readings(w))
    return out, kj


def ini_mask(w):
    if len(w) == 1 or w[:1] not in LET:
        return dig_mask(w)
    return sum(1 << k for c, k in LET.items() if sn._init_ok(c, w))


def dig_mask(t):
    m = 1 << LET[t[0]] if t[:1] in LET else 0
    if len(t) == 1:                                    # E. is E: only the printed digraphs (Ye., Yu.) stand for more
        return m
    for c in sn.EQUIV_INITIALS:
        if t in c:
            for x in c:
                m |= 1 << LET[x[0]]
    return m


def word_pairs(W):
    """pairs of word ids that can relate: a shared surname key (_word_keys), or a row of a given-name table"""
    ix = {w: i for i, w in enumerate(W)}
    P, K = set(), collections.defaultdict(list)
    for i, w in enumerate(W):
        if 1 < len(w) <= 25 and w.isascii():
            for k in sn._word_keys(w):
                K[hash(k)].append(i)
    for g in K.values():
        if 1 < len(g) <= 400:
            P.update((min(a, b), max(a, b)) for a, b in itertools.combinations(g, 2))

    def add(a, b):
        i, j = ix.get(fold(a)), ix.get(fold(b))
        if i is not None and j is not None and i != j:
            P.add((min(i, j), max(i, j)))
    for f, d in (("given_variants_public.tsv", "\t"), ("given_short_forms.tsv", "\t"), ("given_compounds.tsv", "\t"),
                 ("given_name_variants.csv", ","), ("ukru_latin_given.tsv", "\t"), ("catalan_given_names.csv", ",")):
        for r in csv.reader(open(os.path.join(DATA, f), encoding="utf-8"), delimiter=d):
            add(r[0], r[1])
    g = collections.defaultdict(list)
    for r in csv.DictReader(open(os.path.join(DATA, "greek_romanizations.tsv"), encoding="utf-8"), delimiter="\t"):
        g[r["greek"]].append(r["latin"])
    for l in g.values():
        for a, b in itertools.combinations(l, 2):
            add(a, b)
    return P


P_ = ct.c_void_p


class _S(ct.Structure):
    _fields_ = [(k, P_) for k in ("row", "nt", "T", "F", "J", "comma", "glue", "len", "share", "freq", "mask", "dm", "py",
                                  "chr", "off", "rk", "rv")] + [("rm", ct.c_uint64)]


def _lib():
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "block.c")
    tag = hashlib.md5(open(src, "rb").read()).hexdigest()[:10]
    so = os.path.join(os.environ.get("SAMENAME_CACHE", tempfile.gettempdir()), f"samename_block_{os.getuid()}_{tag}.so")
    if not os.path.exists(so):
        tmp = so + f".{os.getpid()}"
        subprocess.check_call(["gcc", "-O3", "-march=native", "-fopenmp", "-shared", "-fPIC", "-ffast-math", "-o", tmp, src, "-lm"])
        os.replace(tmp, so)
    return ct.CDLL(so)


class Names:
    def __init__(s, names, log=lambda *a: None, cache=None):
        s.names = list(names); s.ix = {n: i for i, n in enumerate(s.names)}
        RW = [rows(n) for n in s.names]; log("rows")
        V = {}; vid = lambda w: V.setdefault(w, len(V))
        row = np.r_[0, np.cumsum([len(r) for r in RW])].astype(np.int32); m = int(row[-1])
        nt, comma = np.zeros(m, np.int8), np.zeros(m, np.int8)
        T, J, F = np.full((m, MT), -1, np.int32), np.full((m, MT), -1, np.int32), np.zeros((m, MT), np.int8)
        glue = np.zeros(m, np.uint64); h = lambda x: int.from_bytes(hashlib.blake2b(x.encode(), digest_size=8).digest(), "little") | 1
        for k, (o, c) in enumerate(x for r in RW for x in r):
            nt[k], comma[k] = len(o), c
            for i, (w, f) in enumerate(o):
                T[k, i], F[k, i] = vid(w), f
            for i in range(len(o) - 1):
                if not (o[i][1] == 1 and o[i + 1][1] == 1):
                    J[k, i] = vid(o[i][0] + o[i + 1][0])
            w = [t for t, _ in o]; glue[k] = min(h("".join(w[r:] + w[:r])) for r in range(len(w)))
        W = s.words = list(V); log("words", len(W))
        s.rel = R = {}
        for a, b in word_pairs(W):
            x, y = W[a], W[b]
            if cache is not None and (x, y) in cache:  # word pairs worked out in an earlier run with the same rules
                if cache[x, y]:
                    R[a, b] = cache[x, y]
                continue
            g = sn._given_rel(x, y)[0]; r = sn._surname_rel(x, y)[0]
            if g is not None and g < 3 or r is not None and r < 3:
                R[a, b] = 1
            elif g is not None or r is not None:
                R[a, b] = 3
            if cache is not None:
                cache[x, y] = R.get((a, b), 0)
        log("latin word pairs", len(R))
        mask = np.array([ini_mask(w) for w in W], np.uint32); jk = collections.defaultdict(list)
        cjk = [i for i, w in enumerate(W) if not w.isascii()]
        if cjk:
            for i, w in enumerate(W):
                if w.isascii() and len(w) > 1:
                    jk[japanese.key(w)].append(i)
        homo, one = collections.defaultdict(list), collections.defaultdict(list)
        kana = collections.defaultdict(lambda: ([], []))
        for i in cjk:
            w = W[i]; lat, kj = _cjk_readings(w)
            hit = {V[x] for x in lat if x in V} | {j for k in kj for j in jk.get(k, ())}
            for j in hit:
                R[min(i, j), max(i, j)] = 1
            for k in kj:
                kana[k][0 if japanese.KANA.search(w) and not han.HAN.search(w) else 1].append(i)
            for x in lat | kj:
                if x[:1] in LET:
                    mask[i] |= 1 << LET[x[0]]
            p = [min(han.spellings(ch, "pinyin"), default="") for ch in w]
            if all(p):
                homo[" ".join(p)].append(i)
            if len(w) >= 2:
                for q in range(len(w)):
                    one[w[:q] + "_" + w[q + 1:]].append(i)
        for g in itertools.chain(homo.values(), one.values()):
            if 1 < len(g) <= 400:
                for a, b in itertools.combinations(g, 2):
                    R.setdefault((min(a, b), max(a, b)), 2)
        for g in kana.values():                        # オオカワ / 大川
            if g[0] and len(g[0]) + len(g[1]) <= 400:
                for a, b in itertools.product(g[0], g[0] + g[1]):
                    if a != b:
                        R[min(a, b), max(a, b)] = 1
        log("word pairs", len(R))
        fr = swaps._freq(); ln = np.array([len(w) for w in W]); sh = [swaps.surname_share(w) for w in W]
        a = s.a = dict(row=row, nt=nt, T=T, F=F, J=J, comma=comma, glue=glue, len=np.minimum(np.where([w.isascii() for w in W], ln, 2), 100).astype(np.int8),
                       share=np.array([-1 if x is None else x for x in sh], np.float32), freq=np.array([fr.get(w, 9) for w in W], np.float32), mask=mask,
                       dm=np.array([dig_mask(w) for w in W], np.uint32), py=np.array([w.isascii() and swaps.is_pinyin(w) for w in W], np.int8),
                       chr=np.frombuffer("".join(W).encode("ascii", "replace") + b" " * 40, np.int8), off=np.r_[0, np.cumsum(ln)].astype(np.int64))
        n = len(R); k = np.fromiter((x << 32 | y for x, y in R), np.uint64, n); v = np.fromiter(R.values(), np.uint8, n)
        size = 1 << int(np.ceil(np.log2(n * 2 + 16))); rk, rv = np.zeros(size, np.uint64), np.zeros(size, np.uint8)
        with np.errstate(over="ignore"):
            q = k * np.uint64(0x9E3779B97F4A7C15); q ^= q >> np.uint64(32)
        pos, left = (q & np.uint64(size - 1)).astype(np.int64), np.arange(n)
        while len(left):                               # linear probing, one round per collision depth
            u, fi = np.unique(pos[left], return_index=True); fi = fi[rk[u] == 0]; w = left[fi]
            rk[pos[w]], rv[pos[w]] = k[w] + np.uint64(1), v[w]
            keep = np.ones(len(left), bool); keep[fi] = False; left = left[keep]; pos[left] = (pos[left] + 1) & (size - 1)
        a["rk"], a["rv"] = rk, rv; s._init()

    def _init(s):
        s.C = _lib(); s.a = {k: np.ascontiguousarray(v) for k, v in s.a.items()}
        s.S = _S(*[s.a[k].ctypes.data_as(P_).value for k, _ in _S._fields_[:-1]], len(s.a["rk"]) - 1)

    def __getstate__(s):
        return dict(names=s.names, words=s.words, a=s.a, rel=None)

    def __setstate__(s, d):
        s.__dict__.update(d); s.ix = {n: i for i, n in enumerate(s.names)}; s._init()

    def ids(s, names):
        return np.fromiter((s.ix[n] for n in names), np.int32)

    def pairs(s, a, b, threads=8):
        a, b = np.ascontiguousarray(a, np.int32), np.ascontiguousarray(b, np.int32); o = np.empty((len(a), 8), np.uint8)
        s.C.pairs(ct.byref(s.S), a.ctypes.data_as(P_), b.ctypes.data_as(P_), ct.c_int64(len(a)), o.ctypes.data_as(P_), threads)
        return o
