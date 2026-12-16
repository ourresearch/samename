"""#3593: generation marks. Nick (16 Dec 2026): "Jr./Sr. should be different names." Two marks that differ -> DIFFERENT (Nick's level);
a mark on one side only -> at most COMPATIBLE; the same mark spelled two ways -> FOLD_EQUAL. Cases from #2186's judged
pairs (Opus: 15 of 15 Jr./Sr. pairs on one byline are two people), the #2844 ORCID gold set and the P / N pools
(oxjob #3593 EXPLORE.md), plus look-alikes that are not marks."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import samename  # noqa: E402
from samename import compare  # noqa: E402
from samename.generation import split  # noqa: E402

CASES = [
    # two marks that differ: different names
    ("N. Giordano Jr.", "N. Giordano Sr.", "DIFFERENT"),
    ("Patrick Lightning Sr.", "Patrick Lightning Jr.", "DIFFERENT"),
    ("Smith, John, Jr.", "Smith, John, Sr.", "DIFFERENT"),
    ("Greenwood, James, Sr", "Greenwood, James, Jr.", "DIFFERENT"),
    ("John Smith II", "John Smith III", "DIFFERENT"),
    ("John Smith III", "John Smith IV", "DIFFERENT"),
    ("John Smith Junior", "John Smith Senior", "DIFFERENT"),
    ("John Smith Jnr", "John Smith Snr", "DIFFERENT"),
    ("John Smith 2nd", "John Smith 3rd", "DIFFERENT"),
    ("Albert E. DePrince, Jr.", "A. Eugene DePrince III", "DIFFERENT"),
    ("Silva Filho, José", "José Silva Neto", "DIFFERENT"),
    ("Humbert, François, père", "Humbert, François, fils", "DIFFERENT"),
    # one side marked: still the same name, one side has less
    ("Iztok Fister Jr.", "Iztok Fister", "COMPATIBLE"),
    ("E.C. Moulton", "E.C. Moulton JR.", "COMPATIBLE"),
    ("Wendell Grinton", "Wendell Grinton, Jr.", "COMPATIBLE"),
    ("Evandro Andrade", "Evandro Andrade-II", "COMPATIBLE"),
    ("Charles E. Jacobson", "Charles E. Jacobson, IV", "COMPATIBLE"),
    ("João Silva Filho", "João Silva", "COMPATIBLE"),
    ("Joel Sotero da Cunha Neto", "Joel Sotero da Cunha Neto Sr", "COMPATIBLE"),
    # the same mark, spelled two ways
    ("John Smith Jr.", "John Smith Junior", "FOLD_EQUAL"),
    ("John Smith 2nd", "John Smith II", "FOLD_EQUAL"),
    ("Peter Atta-Adjei Jnr", "Peter Atta-Adjei Junior", "FOLD_EQUAL"),
    ("Oswaldo Pereira de Lima Junior", "Oswaldo Pereira de Lima Jr", "FOLD_EQUAL"),
    ("Smith Jr., John", "John Smith, Jr.", "FOLD_EQUAL"),
    ("Antonio Pereira Filho", "Filho, Antonio Pereira", "FOLD_EQUAL"),
    ("Enoch Meira-Jr", "Enoch Brandão de Souza Meira Junior", "COMPATIBLE"),
    ("Ferreira Jr, Antonio Vicente", "Ferreira-Junior, Antonio", "COMPATIBLE"),
    # Brazilian citation forms where the mark word stands as the surname
    ("MARIA NETO", "Maria de Fátima Canteiro Neto", "COMPATIBLE"),
    ("Jair Borges Barbosa Neto", "Jair B. Neto", "COMPATIBLE"),
    ("Tathiana Guerra Sobrinho", "T. G. Sobrinho", "COMPATIBLE"),
    ("José C. Oliveira Junior", "José Carlos Junior", "COMPATIBLE"),
    # look-alikes that are not marks
    ("Hansen, JR", "J. R. Hansen", "FOLD_EQUAL"),          # capital initials J. R.
    ("Mineharu Ii", "Ii Mineharu", "FOLD_EQUAL"),          # Japanese surname Ii
    ("Zhu, Jr", "Jian Rong Zhu", "SURNAME_ONLY"),          # as before #3593
    ("I. V. Smith", "I. Smith", "COMPATIBLE"),             # initials I. V.
    ("Carlos Junior", "Carlos Silva", "DIFFERENT"),        # Junior as a surname
    ("Miguel Junior Sordi Bortolini", "Miguel Junior Sordi Bortolini", "EXACT"),
]


def test_levels():
    bad = [(a, b, want, compare(a, b)) for a, b, want in CASES if compare(a, b).level != want]
    assert not bad, bad


def test_symmetric():
    for a, b, _ in CASES:
        assert compare(a, b).level == compare(b, a).level, (a, b)


SPLITS = [
    ("Smith, John, Jr.", {"JR"}), ("John Smith Júnior", {"JR"}), ("Riga‐Junior, Luiz Antonio", {"JR"}),
    ("A. A. Chibilev (jr.)", {"JR"}), ("Roman CHMEL Jr. Jr.", {"JR"}), ("Fernando B. Garcia Jr., PhD", {"JR"}),
    ("Martin M. Williams II", {"II"}), ("William H. Bauman Iii", {"III"}), ("Joel Sotero da Cunha Neto Sr", {"NETO", "SR"}),
    ("Hansen, JR", set()), ("Wilson, JR", set()), ("Mineharu Ii", set()), ("Carlos Junior", set()),
    ("Junior, José", set()), ("Wabison Júnior Fernandes dos Santos", set()), ("Kay M. Croonen I", set()),
]


def test_split():
    for name, want in SPLITS:
        assert set(split(name)[1]) == want, (name, split(name))


def test_switch_off():
    samename.FEATURES["generation_marks"] = False
    try:
        assert compare("N. Giordano Jr.", "N. Giordano Sr.").level == "FOLD_EQUAL"     # the behaviour before #3593
    finally:
        samename.FEATURES["generation_marks"] = True
