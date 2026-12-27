"""How much of two printed names agrees, and near misses (oxjob #3972: samename as the first filter over all seat pairs).

compare() answers "same name?". A filter that runs before any other evidence is read needs two more answers, both read
from the printed names alone, neither of which changes the level:

  Result.agreed   (kind, full, initials) how much of the names was seen to agree. kind: FULL (the surname and at least
                  one more full word), INITIALS (the surname and only initials: 'J. Smith' / 'John Smith', and also
                  'J. Smith' / 'J. Smith', which compare() calls EXACT), SURNAME (one word). full and initials count
                  the parts that paired.
  Result.near     on pairs compare() rejects, why one person's bylines could still look like this, or None:
                    typo      every part of the shorter name pairs once a slip is allowed (Dierdre / Deirdre,
                              Libin / Libing, Masa / Masafumi), or the letters run together are one edit apart
                    middle    the first given parts agree, a later part does not (Michael C. / M. A. Coplan), or one
                              side's first given part is a later part of the other (W. S. / Streit Cunningham)
                    extra     a full given name agrees; other full words differ (Raquel Suria Martinez / Raquel
                              Martinez-Garcia, Nancy Mohamed / Nancy Aly El-Sekily)
                    pinyin    as typo, but both words are pinyin syllables, where one letter is usually another name
                              (Libin / Libing; also Wei / Wen)
                    surname   the given names agree and the surname was replaced, kept beside another, or is close
                    han       Chinese-character names one character apart, or that sound the same
A near miss is weak evidence: callers must ask for more (a shared coauthor, similar topics) before using it.
"""
import collections
import re

SMALL = {"de", "da", "do", "dos", "das", "del", "della", "di", "du", "van", "von", "der", "den", "ter", "la", "le", "el",
         "al", "y", "e", "bin", "ibn", "md", "mohd"}


def _edits(x, y, top=2):
    """Damerau-Levenshtein distance, or top + 1 when larger"""
    if abs(len(x) - len(y)) > top:
        return top + 1
    p2, p = None, list(range(len(y) + 1))
    for i, cx in enumerate(x, 1):
        c = [i]
        for j, cy in enumerate(y, 1):
            v = min(p[j] + 1, c[j - 1] + 1, p[j - 1] + (cx != cy))
            if i > 1 and j > 1 and cx == y[j - 2] and x[i - 2] == cy:
                v = min(v, p2[j - 2] + 1)
            c.append(v)
        if min(c) > top:
            return top + 1
        p2, p = p, c
    return p[-1]


_skel = lambda w: re.sub("[aeiouyhw]", "", w)


def close(x, y):
    """two words that one person's bylines may print for one name: a slip, a cut, other vowels"""
    n = min(len(x), len(y))
    if n < 3:
        return False
    if x.startswith(y) or y.startswith(x):
        return True
    d = _edits(x, y)
    if d <= (1 if n < 6 else 2):
        return True
    return n >= 4 and x[0] == y[0] and len(_skel(x)) >= 2 and _skel(x) == _skel(y)


def _same_word(x, y):
    from . import _given_rel, _surname_rel
    return x == y or _surname_rel(x, y)[0] is not None or _given_rel(x, y)[0] is not None


def _same_initial(x, y):
    from . import EQUIV_INITIALS
    return x == y or x[0] == y[0] and 1 in (len(x), len(y)) or any(x in c and y in c for c in EQUIV_INITIALS)


def _small(X, k):
    """a particle: one of SMALL, printed as a word between two other parts"""
    return not X[k][1] and X[k][0] in SMALL and 0 < k < len(X) - 1


def match(A, B):
    """A, B: [(token, is_initial)] in printed order. Greedy pairing, best relation first: [(kind, i, j)], kind one of
    same, close, init (an initial and a word), inits (two initials)"""
    from . import _init_ok
    c = []
    for i, (x, xi) in enumerate(A):
        for j, (y, yi) in enumerate(B):
            off = abs(i - j)
            if not xi and not yi:
                if _same_word(x, y):
                    c.append((0 if x == y else 1, off, i, j, "same"))
                elif close(x, y):
                    c.append((3, off, i, j, "close"))
            elif xi and yi:
                if _same_initial(x, y):
                    c.append((2, off, i, j, "inits"))
            elif _init_ok(x if xi else y, y if xi else x):
                c.append((2 if off == 0 else 4, off, i, j, "init"))
    c.sort()
    ua, ub, out = set(), set(), []
    for _, _, i, j, k in c:
        if i not in ua and j not in ub:
            ua.add(i); ub.add(j); out.append((k, i, j))
    return out


def agreed(A, B):
    m = match(A, B)
    full = sum(k == "same" or k == "close" for k, i, j in m if len(A[i][0]) > 1)
    ini = sum(k in ("init", "inits") for k, i, j in m)
    return ("FULL" if full >= 2 else "INITIALS" if full and ini else "SURNAME", full, ini)


def _first_part(order, taken):
    """index of the first part that is not the paired surname"""
    return next((i for i, (t, ini) in enumerate(order) if i not in taken and not _small(order, i)), None)


def near(A, B, comma_a=False, comma_b=False):
    """kind of near miss for two rejected Latin names (token lists as match() takes them), or None"""
    if not A or not B or len(A) > 7 or len(B) > 7:
        return None
    ja, jb = "".join(t for t, _ in A), "".join(t for t, _ in B)
    from . import SURNAME_MIN_SHARE, swaps
    no_ini = not any(i for _, i in A + B)
    both_py = all(swaps.is_pinyin(t) for t, i in A + B if not i)
    if min(len(ja), len(jb)) >= 6 and len(A) > 1 and len(B) > 1:
        for r in range(len(B)):
            z = "".join(t for t, _ in B[r:] + B[:r])
            if z == ja or no_ini and abs(len(z) - len(ja)) <= 1 and _edits(ja, z, 1) <= 1:
                return "pinyin" if both_py and z != ja else "typo"
    m = match(A, B)
    sur_a = {len(A) - 1} if not comma_a else set(range(1))
    sur_b = {len(B) - 1} if not comma_b else set(range(1))

    def surnameish(i, j):       # the pair can be the surname: last word (or first, before a comma) on one side, or often a surname
        s = swaps.surname_share(A[i][0])
        return i in sur_a or j in sur_b or (s is not None and s >= 0.5)
    anchors = [(i, j) for k, i, j in m if k == "same" and len(A[i][0]) > 1 and not _small(A, i) and surnameish(i, j)]
    best = None
    order = ["typo", "middle", "extra", "pinyin", None]
    for ai, aj in anchors:
        rest = [(k, i, j) for k, i, j in m if (i, j) != (ai, aj)]
        ga = [i for i in range(len(A)) if i != ai and not _small(A, i)]
        gb = [j for j in range(len(B)) if j != aj and not _small(B, j)]
        if not ga or not gb or not rest:
            continue
        ra, rb = {i for _, i, _ in rest}, {j for _, _, j in rest}
        la, lb = [i for i in ga if i not in ra], [j for j in gb if j not in rb]
        full = [(k, i, j) for k, i, j in rest if k in ("same", "close") and len(A[i][0]) > 1 and not _small(A, i)]
        fa, fb = _first_part(A, {ai}), _first_part(B, {aj})
        if not la or not lb:
            cl = [(A[i][0], B[j][0]) for k, i, j in rest if k == "close"]
            kind = ("pinyin" if all(swaps.both_pinyin(x, y) for x, y in cl) else "typo") if cl else "middle"
        elif any(i == fa and j == fb for _, i, j in rest) and (any(A[i][1] for i in la) or any(B[j][1] for j in lb)):
            kind = "middle"
        elif any(k == "same" for k, _, _ in full):
            kind = "extra"
        else:
            kind = None
        if order.index(kind) < order.index(best):
            best = kind
    if best:
        return best
    # the surname itself is close (Barmparousi / Barbarousi), a full given name agrees and nothing is left on both sides
    cl = [(i, j) for k, i, j in m if k == "close" and (i in sur_a or j in sur_b)]
    if cl and any(k == "same" and len(A[i][0]) > 2 for k, i, j in m) and (len(m) >= min(len(A), len(B))):
        return "surname"
    return None


def near_han(a, b):
    """two Han-character names compare() rejects: one character apart, or the same pinyin"""
    from . import han
    ca, cb = han.HAN.findall(a), han.HAN.findall(b)
    if len(ca) != len(cb) or len(ca) < 2:
        return None
    if len(ca) >= 4 and sum((collections.Counter(ca) - collections.Counter(cb)).values()) == 1:
        return "han"
    if sorted(ca) == sorted(cb):
        return "han"
    diff = [(x, y) for x, y in zip(ca, cb) if x != y]
    if len(diff) == 1 and len(ca) >= 4:
        return "han"
    if all(han.spellings(x, "pinyin") and set(han.spellings(x, "pinyin")) & set(han.spellings(y, "pinyin")) for x, y in diff):
        return "han"
    return None


COMMON_GIVEN = 100000     # a given name this many printed names use says nothing once the surname differs (#3503: LR ~1.3)


def rare_given(A, B):
    """the given names that agree across a changed surname are telling: two or more full parts agree, or one that is
    not among the commonest (Li Wang / Li Zhang and Maria ... / Maria ... are not)"""
    from . import swaps
    w = [A[i][0] for k, i, j in match(A, B) if k == "same" and len(A[i][0]) > 1 and not _small(A, i)]
    fr = swaps._freq()
    return len(w) >= 2 or any(fr.get(t, swaps.ABSENT) < COMMON_GIVEN for t in w)
