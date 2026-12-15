"""#3502: capital initials printed together in a mixed-case name ('Loftin, KA') are re-read as initials when the first
reading fails; surnames printed in capitals and whole-capital names are left alone."""
import pytest
import samename
from samename import RANK, compare

OK = lambda a, b: RANK[compare(a, b).level] <= RANK["COMPATIBLE"]


@pytest.mark.parametrize("a,b", [
    ("Loftin, KA", "Keith A. Loftin"), ("ME Cissé", "Mohamed Elmoloud Cisse"), ("MA Mall", "Marcus Mall"),
    ("BO Adegbehingbe", "Bernice Adegbehingbe"), ("Allott, TEH", "Timothy Allott"), ("Graham CA", "Colin A. Graham"),
    ("HAM Kerstjens", "Huib A. M. Kerstjens"), ("BAT Gazendam", "Bart Gazendam"), ("Lana SLB", "Sebastiana Luíza Bragança Lana"),
])
def test_glued_initials_accepted(a, b):
    assert OK(a, b)


@pytest.mark.parametrize("a,b", [
    ("MA Yu", "Ming An Yu"), ("LI Wei", "Lan I. Wei"), ("Jian LV", "Jian Li"), ("KIM Min-ho", "Mi Kyung Ho"),
    ("Fatma Zehra TAN", "Fatma Zehra Savi"), ("Khalida ALİ", "Khalida A. Thejeel"), ("Ding LI", "Ding Liang"),
    ("Loftin, KA", "Kevin B. Loftin"), ("de Moraes, MEA", "de Moraes, MOA"), ("AM Barros", "MA Barros"),
    ("SEKI, Tetsuo", "Takeshi Seki"),
])
def test_not_accepted(a, b):
    assert not OK(a, b)


def test_untouched():
    assert compare("PEMBE DILARA KEÇİCİ", "Pembe Dilara Keçici").level == "FOLD_EQUAL"
    assert compare("MEMİŞOĞLU, FUNDA", "Funda Memişoğlu").level == "FOLD_EQUAL"
    assert compare("WANG LI", "Li Wang").level == "FOLD_EQUAL"


def test_switch_off():
    samename.FEATURES["caps_initials"] = False
    try:
        assert compare("Loftin, KA", "Keith A. Loftin").level == "CONFLICT"
    finally:
        samename.FEATURES["caps_initials"] = True
