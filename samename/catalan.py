"""Catalan / Castilian forms of one given name (Jordi / Jorge, Josep / José, Lluís / Luis), oxjob #2844.

Table: data/catalan_given_names.csv (build/catalan.py + build/catalan_final.py): 130 pairs, both forms registered in
Catalonia (Idescat 2025), each citing its Wikidata items and, for 118, the Wikidata statement linking them ("said to be
the same as", P460); the other 12 rest on a Catalan -> Castilian spelling rule (Emili / Emilio). Judged one name in two
forms by Opus (evidence/judge_catalan.jsonl). Spanish law lets a person register either form, so one researcher prints
both over a career.
"""
import csv
import functools
import os

from .text import DATA, fold


@functools.lru_cache(maxsize=1)
def _pairs():
    out = {}
    for r in csv.DictReader(open(os.path.join(DATA, "catalan_given_names.csv"), encoding="utf-8")):
        out[frozenset((fold(r["catalan"]), fold(r["castilian"])))] = r
    return out


def variant(token_a, token_b):
    """the table row if two folded given-name tokens are the Catalan and Castilian forms of one name, else None"""
    return _pairs().get(frozenset((fold(token_a), fold(token_b))))
