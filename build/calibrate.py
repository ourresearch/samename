"""Likelihood ratio per level: how much more often a level appears for one person's two printed names than for two
people with near names (oxjob #2844, ACCEPTANCE Test 2).

Pairs (#2844 gold, ~/ox/oxdata/same-name-master-function/gold/):
  P  two names printed with one ORCID iD (one person; a few wrong ORCIDs)
  N  two seats on one work with the same parsed surname (mostly two people; a few language copies of one person)
LR(level) = share of P pairs at that level / share of N pairs at that level, by script group. N is conditioned on a
shared surname, so DIFFERENT is rare in N by construction: its LR is not meaningful here.
Pairs are split 80 / 20 by a hash of the pair; fit on 80, check on 20 (Test 2: every level with >= 200 held-out pairs
within a factor of 1.5).
  python3 build/calibrate.py [n_per_set]  -> samename/data/level_lr.csv, prints fit vs held-out
"""
import collections
import csv
import hashlib
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from samename import LEVELS, compare  # noqa: E402
from samename import _script  # noqa: E402

GOLD = os.path.expanduser("~/ox/oxdata/same-name-master-function/gold")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/level_lr.csv")
csv.field_size_limit(10 ** 7)


def load(fn, n, seed):
    rows = [r for r in csv.DictReader(open(f"{GOLD}/{fn}", encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE)
            if r.get("b")]
    return random.Random(seed).sample(rows, min(n, len(rows)))


def group(a, b):
    s = sorted({_script(a), _script(b)})
    return "+".join(s)


def held_out(a, b):
    return int(hashlib.md5(f"{a}\t{b}".encode()).hexdigest(), 16) % 5 == 0


def main(n):
    counts = {split: collections.defaultdict(collections.Counter) for split in ("fit", "test")}
    for kind, fn in (("P", "P_m20.tsv"), ("N", "N_m50.tsv")):
        for r in load(fn, n, 2844):
            lv = compare(r["a"], r["b"], {"country": r.get("cc_a"), "affiliation": r.get("aff_a")},
                         {"country": r.get("cc_b"), "affiliation": r.get("aff_b")}).level
            split = "test" if held_out(r["a"], r["b"]) else "fit"
            for g in ("all", group(r["a"], r["b"])):
                counts[split][(g, kind)][lv] += 1
    rows = []
    groups = sorted({g for (g, _) in counts["fit"]})
    for g in groups:
        for lv in LEVELS:
            res = {}
            for split in ("fit", "test"):
                p, q = counts[split][(g, "P")], counts[split][(g, "N")]
                tp, tq = sum(p.values()), sum(q.values())
                lr = ((p[lv] + 0.5) / (tp + 1)) / ((q[lv] + 0.5) / (tq + 1)) if tp and tq else None
                res[split] = (p[lv], q[lv], lr)
            rows.append([g, lv, *res["fit"], *res["test"]])
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["group", "level", "fit_P", "fit_N", "fit_lr", "test_P", "test_N", "test_lr"])
        for r in rows:
            w.writerow([*r[:4], f"{r[4]:.3g}" if r[4] else "", r[5], r[6], f"{r[7]:.3g}" if r[7] else ""])
    print(f"{'group':18} {'level':13} {'fit P':>6} {'fit N':>6} {'LR':>8}   {'test P':>6} {'test N':>6} {'LR':>8}  ok")
    for g, lv, fp, fn_, flr, tp, tn, tlr in rows:
        if fp + fn_ == 0:
            continue
        ok = ""
        if tp + tn >= 200 and flr and tlr:
            ok = "yes" if max(flr, tlr) / min(flr, tlr) <= 1.5 else "NO"
        f1 = f"{flr:8.3g}" if flr else "       -"
        f2 = f"{tlr:8.3g}" if tlr else "       -"
        print(f"{g:18} {lv:13} {fp:6} {fn_:6} {f1}   {tp:6} {tn:6} {f2}  {ok}")
    print("->", OUT)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 20000)
