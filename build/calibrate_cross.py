"""Likelihood ratio per level for names in two scripts (oxjob #2844, ACCEPTANCE Test 2, cross-script part).

Co-authors on one work (set N) are no use as negatives across scripts: a Cyrillic and a Latin name on one paper are
mostly one person printed twice. So the negatives here are other people who share the surname:
  cyrillic+latin  positives: one ORCID iD printing a Cyrillic and a Latin name (set P). Negatives: the Cyrillic name vs
                  up to 3 Latin names printed with OTHER ORCID iDs that share a surname token once transliterated
                  (Cyrillic family key of #2597's table).
  korean+latin    ORCID records stating a Hangul (or, with a KR affiliation, Hanja) name and a Latin name
                  (gold/ORCID_ko_eval.jsonl), same construction as below.
  han+latin zh / ja   ORCID records stating a Han name and a Latin name (gold/ORCID_han_eval.jsonl: zh groups;
                  gold/ORCID_ja_eval.jsonl: ja group): own pair vs other records' Latin names with the same family
                  spelling.
Split 80 / 20 by a hash of the pair; LR = share at that level among positives / among negatives.
  python3 build/calibrate_cross.py   -> samename/data/level_lr_cross.csv
"""
import collections
import csv
import hashlib
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from samename import LEVELS, compare, swaps  # noqa: E402
from samename import _to_latin  # noqa: E402
from samename.text import tokens  # noqa: E402

GOLD = os.path.expanduser("~/ox/oxdata/same-name-master-function/gold")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/level_lr_cross.csv")
CYR = re.compile(r"[Ѐ-ӿ]")
csv.field_size_limit(10 ** 7)


def held_out(a, b):
    return int(hashlib.md5(f"{a}\t{b}".encode()).hexdigest(), 16) % 5 == 0


def cyr_pairs(n=6000):
    rows = [r for r in csv.DictReader(open(f"{GOLD}/P_m20.tsv", encoding="utf-8"), delimiter="\t",
                                      quoting=csv.QUOTE_NONE) if r.get("b")]
    pos, latin_by_key = [], collections.defaultdict(list)
    for r in rows:
        ca, cb = bool(CYR.search(r["a"])), bool(CYR.search(r["b"]))
        for nm in (r["a"], r["b"]):
            if not CYR.search(nm):
                for t in tokens(nm):
                    if len(t) >= 4:
                        latin_by_key[swaps.family_key(t, "cyrillic")].append((r["grp"], nm))
        if ca != cb:
            c, l = (r["a"], r["b"]) if ca else (r["b"], r["a"])
            pos.append((r["grp"], c, l))
    rnd = random.Random(2844)
    pos = rnd.sample(pos, min(n, len(pos)))
    neg = []
    for grp, c, _ in pos:
        cands = []
        for t in tokens(_to_latin(c)):
            if len(t) >= 4:
                cands += [x for x in latin_by_key.get(swaps.family_key(t, "cyrillic"), []) if x[0] != grp]
        for _, l in rnd.sample(cands, min(3, len(cands))):
            neg.append((c, l))
    return [(c, l) for _, c, l in pos], neg


def han_pairs(fn, group_filter):
    pos, neg = [], []
    for line in open(f"{GOLD}/{fn}", encoding="utf-8"):
        r = json.loads(line)
        if not group_filter(r):
            continue
        latin = r.get("latin_cmp") or r["latin"]
        (pos if r["kind"] == "same" else neg).append((r["han"], latin, r.get("region", "")))
    return pos, neg


def main():
    sets = {}
    p, n = cyr_pairs()
    sets["cyrillic+latin"] = ([(a, b, "") for a, b in p], [(a, b, "") for a, b in n])
    sets["han+latin (zh)"] = han_pairs("ORCID_han_eval.jsonl", lambda r: r["region"] in ("CN", "TW", "HK", "MO", "SG", "MY"))
    sets["han+latin (ja)"] = han_pairs("ORCID_ja_eval.jsonl", lambda r: r["group"] == "ja")
    ko_pos, ko_neg = [], []
    for line in open(f"{GOLD}/ORCID_ko_eval.jsonl", encoding="utf-8"):
        r = json.loads(line)
        (ko_pos if r["kind"] == "same" else ko_neg).append((r["kname"], r["latin_cmp"], ""))
    sets["korean+latin"] = (ko_pos, ko_neg)
    ar_pos, ar_neg = [], []
    for line in open(f"{GOLD}/ORCID_ar_eval.jsonl", encoding="utf-8"):
        r = json.loads(line)
        (ar_pos if r["kind"] == "same" else ar_neg).append((r["aname"], r["latin_cmp"], ""))
    sets["arabic+latin"] = (ar_pos, ar_neg)
    rows = []
    print(f"{'group':16} {'level':13} {'fit +':>6} {'fit -':>6} {'LR':>8}   {'test +':>6} {'test -':>6} {'LR':>8}  ok")
    for g, (pos, neg) in sets.items():
        rnd = random.Random(1)
        pos, neg = rnd.sample(pos, min(len(pos), 8000)), rnd.sample(neg, min(len(neg), 8000))
        c = {s: {k: collections.Counter() for k in "+-"} for s in ("fit", "test")}
        for k, items in (("+", pos), ("-", neg)):
            for a, b, reg in items:
                lv = compare(a, b, {"country": reg}, {"country": reg}).level
                c["test" if held_out(a, b) else "fit"][k][lv] += 1
        for lv in LEVELS:
            res = []
            for s in ("fit", "test"):
                P, N = c[s]["+"], c[s]["-"]
                tp, tn = sum(P.values()), sum(N.values())
                lr = ((P[lv] + 0.5) / (tp + 1)) / ((N[lv] + 0.5) / (tn + 1)) if tp and tn else None
                res.append((P[lv], N[lv], lr))
            (fp, fn_, flr), (tp_, tn_, tlr) = res
            rows.append([g, lv, fp, fn_, flr, tp_, tn_, tlr])
            if fp + fn_ == 0:
                continue
            ok = ""
            if tp_ + tn_ >= 200 and flr and tlr:
                ok = "yes" if max(flr, tlr) / min(flr, tlr) <= 1.5 else "NO"
            print(f"{g:16} {lv:13} {fp:6} {fn_:6} {flr:8.3g}   {tp_:6} {tn_:6} {tlr:8.3g}  {ok}")
        print(f"{g}: {len(pos)} positive, {len(neg)} negative pairs")
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["group", "level", "fit_pos", "fit_neg", "fit_lr", "test_pos", "test_neg", "test_lr"])
        for r in rows:
            w.writerow([*r[:4], f"{r[4]:.3g}" if r[4] else "", r[5], r[6], f"{r[7]:.3g}" if r[7] else ""])
    print("->", OUT)


if __name__ == "__main__":
    main()
