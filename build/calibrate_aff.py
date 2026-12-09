"""Likelihood ratio per compare_aff level (oxjob #3107, ACCEPTANCE Test 2).

LR(level) = P(level | same affiliation) / P(level | not the same affiliation), measured on Opus-labelled pairs drawn
uniformly from OpenAlex (~/ox/oxdata/same-affiliation-master-function/judge/):
  O  two strings printed with one ORCID iD (one person; the AER / MatchAuthors use)   draws D1_O, D5_O, D9_O
  C  two strings on two seats of one work (co-authors)                                draws D2_C, D6_C
Label SAME = same affiliation; every other label except UNCLEAR = not the same (NESTED, SAME_INSTITUTION, RELATED,
CONFLICT, DIFFERENT). Counts get +0.5 (Jeffreys) so a level never seen among "not the same" pairs gets a finite LR. The precision draws
(D3_EX, D7_EX, D8_EX: pairs compare_aff calls EXACT whose #1911 key differs) are reported beside the table, not used
in the fit: they are not uniform.
  python3 build/calibrate_aff.py   -> samename/data/aff_level_lr.csv, prints the table
"""
import collections
import csv
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from samename.aff import LEVELS, compare_aff  # noqa: E402

J = os.path.expanduser("~/ox/oxdata/same-affiliation-master-function/judge")
GOLD = os.path.expanduser("~/ox/oxdata/same-affiliation-master-function/gold")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/aff_level_lr.csv")
DRAWS = {"O": ["D1_O", "D5_O", "D9_O"], "C": ["D2_C", "D6_C"]}
POOLS = {"O": "O_m1000.tsv", "C": "C_m20000.tsv"}
PRECISION = ["D3_EX", "D7_EX", "D8_EX"]
csv.field_size_limit(10 ** 7)


def rows(draw):
    p = f"{J}/{draw}.jsonl"
    return [json.loads(l) for l in open(p, encoding="utf-8")] if os.path.exists(p) else []


def upper95(k, n):
    """one-sided 95% upper bound of a binomial share (Clopper-Pearson; k = 0 gives 1 - 0.05^(1/n))"""
    if n == 0:
        return 1.0
    if k == 0:
        return 1 - 0.05 ** (1 / n)
    lo, hi = k / n, 1.0
    from math import comb
    for _ in range(60):
        mid = (lo + hi) / 2
        cdf = sum(comb(n, i) * mid ** i * (1 - mid) ** (n - i) for i in range(k + 1))
        lo, hi = (mid, hi) if cdf > 0.05 else (lo, mid)
    return hi


def main():
    prec = [r for d in PRECISION for r in rows(d) if r["label"] != "UNCLEAR"]
    prec_wrong = sum(1 for r in prec if compare_aff(r["a"], r["b"]).level == "EXACT" and r["label"] != "SAME")
    prec_n = sum(1 for r in prec if compare_aff(r["a"], r["b"]).level == "EXACT")
    q_hi = upper95(prec_wrong, prec_n)
    out = []
    for g, draws in DRAWS.items():
        judged = [r for d in draws for r in rows(d) if r["label"] not in ("UNCLEAR", "MISSING")]
        if not judged:
            continue
        p, q = collections.Counter(), collections.Counter()
        for r in judged:
            lv = compare_aff(r["a"], r["b"]).level
            (p if r["label"] == "SAME" else q)[lv] += 1
        tp, tq = sum(p.values()), sum(q.values())
        pool = list(csv.DictReader(open(f"{GOLD}/{POOLS[g]}", encoding="utf-8"), delimiter="\t",
                                   quoting=csv.QUOTE_NONE, escapechar="\\"))
        share = collections.Counter(compare_aff(r["a"], r["b"]).level for r in pool)
        for lv in LEVELS:
            lr = ((p[lv] + 0.5) / (tp + 1)) / ((q[lv] + 0.5) / (tq + 1))
            out.append([g, lv, p[lv], q[lv], f"{lr:.3g}", f"{share[lv] / len(pool):.4f}"])
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["group", "level", "same", "not_same", "fit_lr", "pool_share"])
        w.writerows(out)
    print(f"precision draws: {prec_wrong} of {prec_n} EXACT calls judged not the same; 95% upper bound {q_hi:.4f}")
    print(f"{'group':5} {'level':10} {'same':>5} {'not':>5} {'LR':>8} {'pool share':>10}")
    for r in out:
        print(f"{r[0]:5} {r[1]:10} {r[2]:5} {r[3]:5} {r[4]:>8} {r[5]:>10}")
    print("->", OUT)


if __name__ == "__main__":
    main()
