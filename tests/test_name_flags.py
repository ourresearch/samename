"""#3503: Result.given_names_match and Result.surname_in_other_and_given_names_match, read from the two printed names alone. Cases from #3491's
judged cards (Opus judged most of these one person, see the oxjob) and controls. The tuple stays (level, reasons)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import samename  # noqa: E402
from samename import compare, Result  # noqa: E402

# (a, b, surname_in_other_and_given_names_match, given_names_match)
CASES = [
    ("Jessica G. Briggs", "Jessica Briggs Baffoe-Djan", True, False),      # kept maiden name as a middle word
    ("S. K. Young", "Sara Young-Baird", False, False),                     # initials only: not flagged (sio_initials off)
    ("Camila Silveira Cavalheiro", "Camila Cavalheiro Pezzin", True, False),
    ("Pilar Dopazo Fraguío", "MARIA PILAR DOPAZO", False, False),         # first given names differ (Maria Pilar)
    ("Ana Silva Santos", "Pedro Santos Lima", False, False),                # shared surname word, given names differ
    ("Marcela Ševčíková", "Marcela Janošková", False, True),               # surname change
    ("Ana Marija Hošnjak", "Ana Marija Švigir", False, True),
    ("P. Dilara Akın", "Pembe Dilara Keçici", False, True),                # an initial for the first given name
    ("Padmaja Pamidimukkala", "Padmaja Sudhakar", False, True),           # level CONFLICT today; flag still set
    ("Raedersdorf, Sophie", "Sophie Bollinger", False, True),
    ("Qin Wang", "Xia Li", False, False),                                  # different names: no flag
    ("Peter Jones", "Paul Smith", False, False),
    ("Ana Durán", "Ana Escribano Durán", False, False),                     # same printed surname: nothing to flag
    ("John Smith", "J. Smith", False, False),                              # accepted pair: no flag
    ("Wei Zhang", "Zhang Wei", False, False),                              # name order, not a kept surname
    ("Rabia Nur Balcin", "Nur AKBAŞ", False, False),                       # first given names differ
]


def test_flags():
    bad = []
    for a, b, sio, gnm in CASES:
        r = compare(a, b)
        if (r.surname_in_other_and_given_names_match, r.given_names_match) != (sio, gnm):
            bad.append((a, b, r.level, r.surname_in_other_and_given_names_match, r.given_names_match, r.notes))
    assert not bad, bad


def test_result_backward_compatible():
    r = compare("Marcela Ševčíková", "Marcela Janošková")
    level, reasons = r                                   # still a two-field tuple
    assert (level, reasons) == ("DIFFERENT", ["surnames do not agree"])
    assert r == Result("DIFFERENT", ["surnames do not agree"]) and len(r) == 2
    assert r.given_names_match and not r.surname_in_other_and_given_names_match and r.notes
    plain = compare("John Smith", "J. Smith")
    assert plain.surname_in_other_and_given_names_match is False and plain.given_names_match is False and plain.notes == ()
    assert Result._make(["EXACT", []]).given_names_match is False


def test_sio_initials_switch():
    try:
        samename.FEATURES["sio_initials"] = True
        assert compare("S. K. Young", "Sara Young-Baird").surname_in_other_and_given_names_match
    finally:
        samename.FEATURES["sio_initials"] = False


def test_flags_leave_levels_alone():
    """name_flags never changes a level: the same levels with the switch off"""
    try:
        for a, b, _, _ in CASES:
            samename.FEATURES["name_flags"] = True
            on = compare(a, b)
            samename.FEATURES["name_flags"] = False
            off = compare(a, b)
            assert tuple(on) == tuple(off), (a, b)
            assert not off.surname_in_other_and_given_names_match and not off.given_names_match
    finally:
        samename.FEATURES["name_flags"] = True
