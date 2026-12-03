"""Build samename/data/catalan_given_names.csv: Catalan / Castilian forms of one given name, each row citing Wikidata.

Input: data/catalan_candidates.csv (build/catalan.py), the Opus verdicts on them (oxjob #2844
evidence/judge_catalan.jsonl: an LLM only judged; nothing here calls one), Wikidata facts per name
(~/ox/oxdata/same-name-master-function/sources/wikidata_name_items.csv, build/wikidata_names.py), and OpenAlex counts
from the #2844 gold pairs (P: one ORCID iD; N: two co-authors on one work).

Kept: pairs the judge labelled CA_ES (one is the Catalan form and the other the Castilian form of one name) that
Wikidata links (P460) or a spelling rule derives; a pair with neither is dropped (Alexandre / Álex, 3 Dec 2026).
Columns:
  catalan, castilian      the two forms (lowercase, accents kept); the Catalan side is the one whose Wikidata item has
                          language of work or name (P407) Catalan (Q7026), else the input side of a spelling rule
  sex                     M / W (Idescat)
  n_catalan, n_castilian  people registered with the name in Catalonia (Idescat 2025)
  wd_catalan, wd_castilian  Wikidata given-name items for each form (the ones tagged Catalan / Spanish first)
  wd_statement            the Wikidata statements linking them: "Qa P460 Qb" (said to be the same as), space-separated;
                          empty when Wikidata has both items but no direct link
  rule                    Catalan -> Castilian spelling rule (build/catalan.py RULES), if one derives the pair
  oa_orcid_es, oa_orcid, oa_coauthor   OpenAlex pairs: one ORCID iD in Spain, one ORCID iD anywhere, two co-authors
"""
import collections
import csv
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from samename.text import fold, tokens  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catalan import rewrites  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data")
JUDGE = os.path.expanduser("~/ox/oxjobs/working/same-name-master-function/evidence/judge_catalan.jsonl")
ITEMS = os.path.expanduser("~/ox/oxdata/same-name-master-function/sources/wikidata_name_items.csv")
GOLD = os.path.expanduser("~/ox/oxdata/same-name-master-function/gold")
csv.field_size_limit(10 ** 7)


def openalex_counts(keys):
    c = collections.defaultdict(collections.Counter)
    for kind, fn in (("P", "P_m20.tsv"), ("N", "N_m50.tsv")):
        for r in csv.DictReader(open(f"{GOLD}/{fn}", encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
            if r.get("b") is None:
                continue
            ta, tb = tokens(r["a"]), tokens(r["b"])
            oa = [t for t in ta if t not in tb]
            ob = [t for t in tb if t not in ta]
            if len(oa) == 1 and len(ob) == 1:
                k = frozenset((oa[0], ob[0]))
                if k in keys:
                    c[k][kind] += 1
                    if kind == "P" and "ES" in (r.get("cc_a"), r.get("cc_b")):
                        c[k]["P_ES"] += 1
    return c


def main():
    items = collections.defaultdict(list)
    for r in csv.DictReader(open(ITEMS, encoding="utf-8")):
        items[r["name"].lower()].append(r)
    verdict = {}
    for l in open(JUDGE, encoding="utf-8"):
        j = json.loads(l)
        verdict[(j["a"], j["b"], j["sex"])] = j["label"]
    kept = [r for r in csv.DictReader(open(f"{DATA}/catalan_candidates.csv", encoding="utf-8"))
            if verdict.get((r["a"], r["b"], r["sex"])) == "CA_ES"]
    counts = openalex_counts({frozenset((fold(r["a"]), fold(r["b"]))) for r in kept})

    def tagged(name, lang):
        return [it for it in items.get(name, []) if lang in it["langs"].split()]

    out, no_wd, dropped = [], [], []
    for r in kept:
        a, b = r["a"], r["b"]
        rule = next((s[5:] for s in r["source"].split() if s.startswith("rule:")), "")
        if tagged(a, "Q7026") and not tagged(b, "Q7026"):
            ca, es = a, b
        elif tagged(b, "Q7026") and not tagged(a, "Q7026"):
            ca, es = b, a
        elif rule:                                     # rules rewrite Catalan -> Castilian
            ca, es = (a, b) if b.upper() in rewrites(a.upper()) else (b, a)
        else:
            ca, es = (b, a) if tagged(a, "Q1321") else (a, b)
        n = {a: r["n_a"], b: r["n_b"]}
        wd_ca = [it["item"] for it in tagged(ca, "Q7026")] or [it["item"] for it in items.get(ca, [])]
        wd_es = [it["item"] for it in tagged(es, "Q1321")] or [it["item"] for it in items.get(es, [])]
        stmts = set()
        for it in items.get(ca, []):
            for other in items.get(es, []):
                if other["item"] in it["p460"].split() or it["item"] in other["p460"].split():
                    stmts.add(f"{it['item']} P460 {other['item']}")
        if not wd_ca or not wd_es:
            no_wd.append(f"{ca}/{es}")
        if not stmts and not rule:                     # items but no Wikidata link and no rule: not cited, dropped
            dropped.append(f"{ca}/{es}")
            continue
        c = counts.get(frozenset((fold(a), fold(b))), collections.Counter())
        out.append([ca, es, r["sex"], n[ca], n[es], " ".join(wd_ca[:3]), " ".join(wd_es[:3]), " ".join(sorted(stmts)),
                    rule, c["P_ES"], c["P"], c["N"]])
    out.sort(key=lambda x: -min(int(x[3]), int(x[4])))
    with open(f"{DATA}/catalan_given_names.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["catalan", "castilian", "sex", "n_catalan", "n_castilian", "wd_catalan", "wd_castilian",
                    "wd_statement", "rule", "oa_orcid_es", "oa_orcid", "oa_coauthor"])
        w.writerows(out)
    linked = sum(1 for x in out if x[7])
    print(f"{len(out)} pairs -> {DATA}/catalan_given_names.csv; Wikidata P460 link: {linked}; "
          f"rule only (both items, no direct link): {len(out) - linked}; an item missing: {len(no_wd)} {no_wd[:12]}; "
          f"dropped (no link, no rule): {dropped}")


if __name__ == "__main__":
    main()
