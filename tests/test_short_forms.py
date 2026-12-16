"""#3501: short forms of given names from Wiktionary (switch short_forms). Hand cases from #3491's judged cards
(Opus: one person) and guards."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import samename  # noqa: E402
from samename import RANK, compare  # noqa: E402

ACCEPT = [
    ("Desmond C Winter", "Des Winter"),                 # Wiktionary: Des, short form of Desmond
    ("Nikos Papanikolaou", "Niko Papanikolaou"),        # Wiktionary: Greek vocative Νίκο of Νίκος
    ("Tatiana Churilova", "Tanya Churilova"),           # Wiktionary: Tanya, diminutive of Tatiana
    ("Phillip L. R. Nicolson", "Pip Nicolson"),         # Wiktionary: Pip, diminutive of Philip / Phillip
]
REJECT = [
    ("Strauß, Andrea", "Strauß, Andreas"),              # Andrea (Greek vocative) is a female name of its own: dropped
    ("Weiming Zhang", "Wei Zhang"),                     # no short-form rule for Chinese syllables
    ("Adriana Filipescu", "Adrian Filipescu"),          # no table row, no letter rule
]


def test_accept():
    for a, b in ACCEPT:
        r = compare(a, b)
        assert RANK[r.level] <= RANK["COMPATIBLE"], (a, b, r)


def test_reject():
    for a, b in REJECT:
        r = compare(a, b)
        assert RANK[r.level] > RANK["COMPATIBLE"], (a, b, r)


def test_switch_off():
    old = dict(samename.FEATURES)
    try:
        samename.FEATURES["short_forms"] = False
        assert compare("Desmond K Wintour", "Des Wintour").level == "CONFLICT"
    finally:
        samename.FEATURES.update(old)
