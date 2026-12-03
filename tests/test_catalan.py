"""Catalan / Castilian given names (samename.catalan), oxjob #2844."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from samename import catalan  # noqa: E402

SAME = [("Jordi", "Jorge"), ("Josep", "José"), ("Joan", "Juan"), ("Lluís", "Luis"), ("Xavier", "Javier"),
        ("Mercè", "Mercedes"), ("Neus", "Nieves"), ("Ricard", "Ricardo"), ("Emili", "Emilio"), ("Joaquim", "Joaquín")]
APART = [("Jaume", "Santiago"), ("Joan", "Iván"), ("Pau", "Paulino"), ("Marc", "Marco"), ("Enric", "Erik"),
         ("Abel", "Albert"), ("Jordi", "George")]


def test_same():
    assert not [p for p in SAME if not catalan.variant(*p)]


def test_apart():
    assert not [p for p in APART if catalan.variant(*p)]


def test_every_row_cites_wikidata():
    rows = catalan._pairs().values()
    assert all(r["wd_catalan"] and r["wd_castilian"] for r in rows)
    assert all(r["wd_statement"] or r["rule"] for r in rows)
