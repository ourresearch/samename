"""Measure the new rule families on the #2844 gold pairs (~/ox/oxdata/same-name-master-function/gold/).

  python3 build/attest.py han      Han name <-> Latin name pairs (set X: two seats of one work, one in Han script):
                                   share explained by pinyin, Cantonese, Hokkien readings, by country; which
                                   spellings (char, reading, spelling) are attested -> data/han_attested.csv
  python3 build/attest.py catalan  Catalan candidate pairs: how often each joins two names of one ORCID iD (set P)
                                   vs two co-authors of one work (set N), Spain vs elsewhere
  python3 build/attest.py dialect  same-surname-character pairs across pinyin / Taiwanese / Cantonese / Hokkien spellings (Chan / Chen),
                                   P vs N
  python3 build/attest.py uzbek    pairs that differ only by x / h / kh (set P vs set N), under candidate gates

Zero LLM calls. Outputs go to stdout and samename/data/.
"""
import collections
import csv
import functools
import os
import re
import sys
import unicodedata

GOLD = os.path.expanduser("~/ox/oxdata/same-name-master-function/gold")
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data")
csv.field_size_limit(10 ** 7)


def fold(s):
    s = (s or "").replace("ı", "i").replace("ł", "l").replace("ø", "o").replace("ß", "ss")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).lower()


def tokens(name):
    return [t for t in re.split(r"[^a-z]+", fold(name)) if t]


def load(kind):
    """largest pulled file of the set (P / N / X)"""
    files = sorted((f for f in os.listdir(GOLD) if f.startswith(kind + "_m")), key=lambda f: int(f[3:-4]))
    path = os.path.join(GOLD, files[0])
    rows = csv.DictReader(open(path, encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE)
    return path, [{k: (v or "") for k, v in r.items() if k} for r in rows if r.get("b") is not None]


# ---------------------------------------------------------------- Han <-> Latin
HAN = re.compile(r"[㐀-鿿\U00020000-\U0003134f]")
HAN_ONLY = re.compile(r"^[㐀-鿿\U00020000-\U0003134f\s,，·・]+$")


@functools.lru_cache(maxsize=1)
def tables():
    canto, hok = collections.defaultdict(list), collections.defaultdict(list)
    for r in csv.DictReader(open(f"{DATA}/han_cantonese.csv", encoding="utf-8")):
        for sp in r["spellings"].split():
            canto[r["char"]].append((r["jyutping"], sp))
    for r in csv.DictReader(open(f"{DATA}/han_hokkien.csv", encoding="utf-8")):
        for sp in r["spellings"].split():
            hok[r["char"]].append((r["poj"], sp))
    from pypinyin import pinyin, Style
    return canto, hok, pinyin, Style


def pinyin_readings(ch):
    _, _, pinyin, Style = tables()
    out = []
    for r in pinyin(ch, style=Style.NORMAL, heteronym=True)[0]:
        r = r.replace("ü", "v")
        for sp in {r, r.replace("v", "u"), r.replace("v", "yu")}:
            out.append((r, sp))
    return out


@functools.lru_cache(maxsize=1)
def taiwan_table():
    """#2579 work/romanization.py: pinyin syllable -> Wade-Giles / Gwoyeu Romatzyh / Tongyong / passport spellings"""
    sys.path.insert(0, os.path.expanduser("~/ox/oxjobs/working/merge-faculty-page-data/work"))
    import romanization
    return romanization.table()


def taiwan_readings(ch):
    t = taiwan_table()
    out = []
    for rd, _ in pinyin_readings(ch):
        for sysname, sps in t.get(rd, {}).items():
            out += [(rd, sp) for sp in sps]
    return out


def readings(ch, system):
    canto, hok, _, _ = tables()
    if system == "pinyin":
        return pinyin_readings(ch)
    if system == "taiwan":
        return taiwan_readings(ch)
    return (canto if system == "cantonese" else hok).get(ch, [])


def segment(chars, latin, system):
    """Can the Latin string (letters only, in order) be spelled as one reading per Han char, in order?
    Returns the list of (char, reading, spelling) used, or None."""
    @functools.lru_cache(maxsize=None)
    def go(i, j):
        if i == len(chars):
            return () if j == len(latin) else None
        for rd, sp in readings(chars[i], system):
            if latin.startswith(sp, j):
                rest = go(i + 1, j + len(sp))
                if rest is not None:
                    return ((chars[i], rd, sp),) + rest
        return None
    return go(0, 0)


def han_latin_fit(han, latin_name, system):
    """Han name (surname first) vs Latin name in either order: surname first or last, given syllables split or joined"""
    chars = [c for c in han if HAN.match(c)]
    toks = tokens(latin_name)
    if not (2 <= len(chars) <= 4) or not toks:
        return None
    orders = [toks]
    if len(toks) >= 2:
        orders += [toks[-1:] + toks[:-1], toks[1:] + toks[:1]]
    for o in orders:                       # the Han name is surname first; try the Latin tokens rotated to match
        hit = segment(tuple(chars), "".join(o), system)
        if hit:
            return hit
    return None


def run_han(kind="X"):
    path, rows = load(kind)
    print("X pairs:", f"{len(rows):,}", "from", path)
    stats = collections.defaultdict(collections.Counter)
    attested = collections.Counter()
    examples = collections.defaultdict(list)
    for r in rows:
        a, b = r["a"], r["b"]
        if HAN_ONLY.match(a) and not HAN.search(b):
            han, lat, cc = a, b, r["cc_a"] or r["cc_b"]
        elif HAN_ONLY.match(b) and not HAN.search(a):
            han, lat, cc = b, a, r["cc_b"] or r["cc_a"]
        else:
            continue
        grp = cc if cc in ("CN", "TW", "HK", "MO", "SG", "MY", "PH", "ID", "JP", "KR", "US") else "other"
        stats[grp]["han_latin_pairs"] += 1
        fits = {}
        for system in ("pinyin", "taiwan", "cantonese", "hokkien"):
            fits[system] = han_latin_fit(han, lat, system)
        for system, hit in fits.items():
            if hit:
                stats[grp][system] += 1
                if system in ("cantonese", "hokkien") and not fits["pinyin"] and not fits["taiwan"]:
                    stats[grp][system + "_not_pinyin"] += 1   # not pinyin and not a Taiwanese romanization
                    for ch, rd, sp in hit:
                        attested[(system, ch, rd, sp)] += 1
                    if len(examples[(grp, system)]) < 6:
                        examples[(grp, system)].append(f"{han} = {lat}")
        if not any(fits.values()):
            stats[grp]["none"] += 1
    cols = ["han_latin_pairs", "pinyin", "taiwan", "cantonese", "cantonese_not_pinyin", "hokkien", "hokkien_not_pinyin", "none"]
    print("country\t" + "\t".join(cols))
    for g in sorted(stats, key=lambda g: -stats[g]["han_latin_pairs"]):
        print(g + "\t" + "\t".join(str(stats[g][c]) for c in cols))
    for k, v in sorted(examples.items()):
        print(k, "; ".join(v))
    with open(f"{DATA}/han_attested_{kind}.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["system", "char", "reading", "spelling", "n_pairs"])
        for (s, ch, rd, sp), n in sorted(attested.items(), key=lambda kv: -kv[1]):
            w.writerow([s, ch, rd, sp, n])
    print(len(attested), "attested (system, char, reading, spelling) ->", f"{DATA}/han_attested.csv")


# ---------------------------------------------------------------- Catalan
def diff_tokens(a, b):
    ta, tb = tokens(a), tokens(b)
    oa = [t for t in ta if t not in tb]
    ob = [t for t in tb if t not in ta]
    return oa, ob


def run_catalan():
    pairs = {}
    for r in csv.DictReader(open(f"{DATA}/catalan_given_names.csv", encoding="utf-8")):
        pairs[frozenset((fold(r["a"]), fold(r["b"])))] = r
    out = collections.defaultdict(collections.Counter)
    ex = collections.defaultdict(list)
    for kind in ("P", "N"):
        path, rows = load(kind)
        print(kind, f"{len(rows):,}", "pairs from", path)
        for r in rows:
            oa, ob = diff_tokens(r["a"], r["b"])
            if len(oa) != 1 or len(ob) != 1:
                continue
            key = frozenset((oa[0], ob[0]))
            if key not in pairs:
                continue
            es = "ES" if "ES" in (r["cc_a"], r["cc_b"]) else "other"
            out[tuple(sorted(key))][kind + "_" + es] += 1
            if len(ex[tuple(sorted(key))]) < 2:
                ex[tuple(sorted(key))].append(f"{kind}: {r['a']} | {r['b']}")
    print("pair\tsource\tP_ES\tP_other\tN_ES\tN_other\texample")
    for k, c in sorted(out.items(), key=lambda kv: -(kv[1]["P_ES"] + kv[1]["P_other"])):
        src = pairs[frozenset(k)]["source"][:40]
        print(f"{k[0]}/{k[1]}\t{src}\t{c['P_ES']}\t{c['P_other']}\t{c['N_ES']}\t{c['N_other']}\t{ex[k][0][:90]}")


# ---------------------------------------------------------------- Uzbek x / h
UZ_SHAPE = re.compile(r"(o['ʻ‘’`]|g['ʻ‘’`]|\bqizi\b|\bkizi\b|\bo['ʻ‘’`]?g['ʻ‘’`]?li\b|\bugli\b|"
                      r"(ov|ova|ev|eva|yev|yeva|boyev|boyeva)\b|(jon|bek|xon|khon|oy|nisa|gul)\b)", re.I)
CENTRAL_ASIA = {"UZ", "TJ", "KZ", "KG", "TM", "AZ"}


def xh_key(t):
    return re.sub(r"kh|x|h", "H", t)


def run_uzbek():
    for kind in ("P", "N"):
        path, rows = load(kind)
        c = collections.Counter()
        ex = collections.defaultdict(list)
        for r in rows:
            oa, ob = diff_tokens(r["a"], r["b"])
            if not oa or len(oa) != len(ob):
                continue
            if sorted(map(xh_key, oa)) != sorted(map(xh_key, ob)):
                continue
            if not any(re.search("x", t) for t in oa + ob):
                continue                                    # kh / h only: already TK01 / CY04 territory
            shape = bool(UZ_SHAPE.search(r["a"]) or UZ_SHAPE.search(r["b"]))
            ca = bool({r["cc_a"], r["cc_b"]} & CENTRAL_ASIA)
            aff = bool(re.search(r"uzbek|o'zbek|tashkent|toshkent|samarkand|samarqand|fergana|farg|andijan|"
                                 r"namangan|bukhara|buxoro|nukus|karakalpak|termez|urgench|jizzakh|navoi|qarshi|"
                                 r"tajik|dushanbe|baku|azerbaijan|kazakh|almaty|bishkek", (r.get("aff_a", "") + r.get("aff_b", "")).lower()))
            for gate, ok in (("all", True), ("name_shape", shape), ("country", ca), ("affiliation", aff),
                             ("shape_or_place", shape or ca or aff), ("no_signal", not (shape or ca or aff))):
                if ok:
                    c[gate] += 1
                    if len(ex[gate]) < 5:
                        ex[gate].append(f"{r['a']} | {r['b']} [{r['cc_a']}]")
        print(f"== {kind} ({path}): pairs that differ only by x / h / kh")
        for g in ("all", "name_shape", "country", "affiliation", "shape_or_place", "no_signal"):
            print(f"  {g}\t{c[g]}\t" + "; ".join(ex[g][:4]))


# ---------------------------------------------------------------- dialect surnames (Latin <-> Latin)
def surname_chars(min_n=30):
    """Han surname characters, from the first character of Han-only bylines in set X"""
    _, rows = load("X")
    c = collections.Counter()
    for r in rows:
        for nm in (r["a"], r["b"]):
            if HAN_ONLY.match(nm):
                ch = [x for x in nm if HAN.match(x)]
                if 2 <= len(ch) <= 4:
                    c[ch[0]] += 1
    return [ch for ch, n in c.items() if n >= min_n]


def surname_map():
    """token -> {(char, system)}: every Latin spelling of a surname character in pinyin, Taiwanese, Cantonese, Hokkien"""
    m = collections.defaultdict(set)
    for ch in surname_chars():
        for system in ("pinyin", "taiwan", "cantonese", "hokkien"):
            for _, sp in readings(ch, system):
                m[sp].add((ch, system))
    return m


def run_dialect():
    m = surname_map()
    print(len(m), "surname spellings")
    out = collections.defaultdict(collections.Counter)
    ex = {}
    for kind in ("P", "N"):
        path, rows = load(kind)
        for r in rows:
            oa, ob = diff_tokens(r["a"], r["b"])
            if len(oa) != 1 or len(ob) != 1 or len(oa[0]) < 2 or len(ob[0]) < 2:
                continue
            a, b = oa[0], ob[0]
            shared = {ch for ch, _ in m.get(a, ())} & {ch for ch, _ in m.get(b, ())}
            if not shared:
                continue
            sa = {s for ch, s in m[a] if ch in shared}
            sb = {s for ch, s in m[b] if ch in shared}
            kinds = "dialect" if (sa | sb) & {"cantonese", "hokkien"} and not ({"pinyin", "taiwan"} & sa and {"pinyin", "taiwan"} & sb) else "mandarin"
            key = (min(a, b), max(a, b), "".join(sorted(shared))[:3], kinds)
            out[key][kind] += 1
            ex.setdefault((key, kind), f"{r['a']} | {r['b']} [{r.get('cc_a', '')}]")
    print("a\tb\tchars\tkind\tP\tN\texample")
    for k, c in sorted(out.items(), key=lambda kv: -(kv[1]["P"] * 10 + kv[1]["N"]))[:70]:
        print("\t".join(k) + f"\t{c['P']}\t{c['N']}\t" + ex.get((k, "P"), ex.get((k, "N"), ""))[:80])


# ---------------------------------------------------------------- the packaged x / kh / h rule
def run_xh():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    from samename import xh
    for kind in ("P", "N"):
        path, rows = load(kind)
        c, ex = collections.Counter(), collections.defaultdict(list)
        for r in rows:
            lv = xh.compare(r["a"], r["b"], {"country": r["cc_a"], "affiliation": r.get("aff_a", "")},
                            {"country": r["cc_b"], "affiliation": r.get("aff_b", "")})
            if lv:
                c[lv] += 1
                if len(ex[lv]) < 8:
                    ex[lv].append(f"{r['a']} | {r['b']} [{r['cc_a']}]")
        print(f"== {kind} {len(rows):,} pairs ({os.path.basename(path)}):", dict(c))
        for lv, e in ex.items():
            print("  ", lv, "::", "; ".join(e))


if __name__ == "__main__":
    if sys.argv[1] == "han":
        run_han(sys.argv[2] if len(sys.argv) > 2 else "X"); sys.exit()
    {"catalan": run_catalan, "uzbek": run_uzbek, "dialect": run_dialect, "xh": run_xh}[sys.argv[1]]()
