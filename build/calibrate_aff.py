"""Likelihood ratio per compare_aff level (oxjob #3107, ACCEPTANCE Test 2).

LR(level) = P(level | same affiliation) / P(level | not the same affiliation), measured on Opus-labelled pairs drawn
uniformly from OpenAlex (~/ox/oxdata/same-affiliation-master-function/judge/):
  O  two strings printed with one ORCID iD (one person; the AER / MatchAuthors use)   draws D1_O, D5_O, D9_O
  C  two strings on two seats of one work (co-authors)                                draws D2_C, D6_C
Label SAME = same affiliation; every other label except UNCLEAR = not the same (NESTED, SAME_INSTITUTION, RELATED,
CONFLICT, DIFFERENT). Counts get +0.5 (Jeffreys) so a level never seen among "not the same" pairs gets a finite LR. The precision draws
(D3_EX, D7_EX, D8_EX: pairs compare_aff calls EXACT whose #1911 key differs) are reported beside the table, not used
in the fit: they are not uniform.
Second ratio (Nick, 15 Dec 2026): LR_inst(level) = P(level | same institution) / P(level | not the same institution), where
same institution = label SAME, NESTED or SAME_INSTITUTION. Rubric v1's CONFLICT mixed "another campus" (now
SAME_INSTITUTION) with "look-alike name elsewhere" (now DIFFERENT), so those pairs take their rubric v2 label from
RELABEL_V2.jsonl (judge.py RELABEL_V2); v1 and v2 differ only there. Rubric v3 (16 Dec 2026) moves a body formally part
of another from RELATED to NESTED: every pair judged RELATED takes its v3 label from RELABEL_V3.jsonl. Rubric v4 (16 Dec
2026, Nick) counts a university's own hospital as part of it: every pair still RELATED takes its v4 label from RELABEL_V4.jsonl.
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
DRAWS = {"O": ["D1_O", "D5_O", "D9_O", "D11_O", "D13_O", "D15_O", "D17_O", "D19_O"], "C": ["D2_C", "D6_C"]}   # D11_O, D13_O (rubric v2) added 15 Dec, D15_O, D17_O (v3), D19_O (v4) 16 Dec, after their held-out checks
POOLS = {"O": "O_m1000.tsv", "C": "C_m20000.tsv"}
PRECISION = ["D3_EX", "D7_EX", "D8_EX"]
csv.field_size_limit(10 ** 7)


def rows(draw):
    p = f"{J}/{draw}.jsonl"
    return [json.loads(l) for l in open(p, encoding="utf-8")] if os.path.exists(p) else []


def relabels():
    """(a, b) -> label under the current rubric: RELABEL_V2 (v1's CONFLICT pairs), then RELABEL_V3 (every pair judged
    RELATED, re-judged after Nick's 16 Dec ruling: a body formally part of another is NESTED), then RELABEL_V4 (every pair
    still RELATED, re-judged after his second 16 Dec ruling: a university's own hospital is part of it)"""
    out = {}
    for d in ("RELABEL_V2", "RELABEL_V3", "RELABEL_V4"):
        out.update({(r["a"], r["b"]): r["label"] for r in rows(d) if r["label"] != "MISSING"})
    return out


INST = {"SAME", "NESTED", "SAME_INSTITUTION"}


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
    rl = relabels()
    for g, draws in DRAWS.items():
        judged = [dict(r, label=rl.get((r["a"], r["b"]), r["label"])) for d in draws for r in rows(d)]
        judged = [r for r in judged if r["label"] not in ("UNCLEAR", "MISSING")]
        if not judged:
            continue
        p, q, pi, qi = (collections.Counter() for _ in range(4))
        for r in judged:
            lv = compare_aff(r["a"], r["b"]).level
            lab = r["label"]
            (p if lab == "SAME" else q)[lv] += 1
            if lab != "CONFLICT":                    # a CONFLICT pair with no v2 label is left out of the inst fit
                (pi if lab in INST else qi)[lv] += 1
        tp, tq, tpi, tqi = sum(p.values()), sum(q.values()), sum(pi.values()), sum(qi.values())
        pool = list(csv.DictReader(open(f"{GOLD}/{POOLS[g]}", encoding="utf-8"), delimiter="\t",
                                   quoting=csv.QUOTE_NONE, escapechar="\\"))
        share = collections.Counter(compare_aff(r["a"], r["b"]).level for r in pool)
        for lv in LEVELS:
            lr = ((p[lv] + 0.5) / (tp + 1)) / ((q[lv] + 0.5) / (tq + 1))
            lri = ((pi[lv] + 0.5) / (tpi + 1)) / ((qi[lv] + 0.5) / (tqi + 1))
            out.append([g, lv, p[lv], q[lv], f"{lr:.3g}", pi[lv], qi[lv], f"{lri:.3g}", f"{share[lv] / len(pool):.4f}"])
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["group", "level", "same", "not_same", "fit_lr", "inst_same", "inst_not_same", "fit_lr_inst",
                    "pool_share"])
        w.writerows(out)
    print(f"precision draws: {prec_wrong} of {prec_n} EXACT calls judged not the same; 95% upper bound {q_hi:.4f}")
    print(f"{'':16} {'same affiliation':>22} {'same institution':>22}")
    print(f"{'group':5} {'level':16} {'same':>6} {'not':>6} {'LR':>8} {'same':>6} {'not':>6} {'LR':>8} {'pool share':>10}")
    for r in out:
        print(f"{r[0]:5} {r[1]:16} {r[2]:6} {r[3]:6} {r[4]:>8} {r[5]:6} {r[6]:6} {r[7]:>8} {r[8]:>10}")
    print("->", OUT)


if __name__ == "__main__":
    main()
