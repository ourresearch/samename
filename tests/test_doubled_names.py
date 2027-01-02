"""Names printed twice (oxjob #4556): the doubled form is the single name; a true surname + given name that are the same word
keeps its own answers."""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
import pytest
import samename
from samename import RANK, compare
from samename.block import CLASSES, Names

OK = RANK["COMPATIBLE"]
SAME = [("Enizar", x) for x in ("Enizar Enizar", "Enizar, Enizar", "Enizar - Enizar", "Enizar-Enizar", ". Enizar", "Enizar -",
                                "ENIZAR ENIZAR", "Enizar Enizar Enizar")] + [
    ("Иванов", "Иванов Иванов"), ("Ivanov", "Иванов Иванов"), ("Νεραντζής", "Νεραντζής Νεραντζής"), ("김", "김 김"),
    ("José", "Jose José"), ("Ali", "Ali Ali"), ("Takeshi Kamiya", "Takeshi Kamiya Takeshi Kamiya"), ("L. Li", "Li Li"),
    ("王伟", "王伟 王伟"), ("林韋仲", "林韋仲 林韋仲"), ("王伟", "王伟, 王伟"), ("王偉", "王伟 王伟"), ("田中太郎", "田中太郎 田中太郎"),
    ("Wang Wei", "王伟 王伟"), ("W. Wang", "王伟 王伟"), ("김민수", "김민수 김민수"), ("Kim Minsu", "김민수 김민수")]
APART = [("Enizar Enizar", "Budi Enizar"), ("Li Li", "Wei Li"), ("Ali Ali", "H. Ali"), ("Lu Lu", "Wei Lu"),
         ("王伟 王伟", "王芳"), ("王伟 王伟", "李伟"), ("王伟 王伟", "王芳 王芳"), ("王伟 王伟", "Li Na"), ("李 李", "李伟")]


@pytest.mark.parametrize("a,b", SAME)
def test_same(a, b):
    assert RANK[compare(a, b).level] <= OK and RANK[compare(b, a).level] <= OK


@pytest.mark.parametrize("a,b", APART)
def test_apart(a, b):
    assert RANK[compare(a, b).level] > OK and RANK[compare(b, a).level] > OK


@pytest.mark.parametrize("a,b,level", [
    ("Enizar", "Enizar Enizar", "COMPATIBLE"), ("Li", "Li Li", "COMPATIBLE"), ("Иванов", "Иванов Иванов", "COMPATIBLE"),
    ("Enizar", "Enizar -", "FOLD_EQUAL"), ("Enizar Enizar", "Enizar, Enizar", "FOLD_EQUAL"),      # the same words
    ("王伟", "王伟 王伟", "FOLD_EQUAL")])                                                       # a full name twice
def test_level(a, b, level):
    """one word once and twice is COMPATIBLE, not FOLD_EQUAL: 'Li Li' can be a surname and a given name (Nick, 2 Jan 2027)"""
    assert compare(a, b).level == compare(b, a).level == level


def test_switch():
    samename.FEATURES["doubled_cjk"] = False
    try:
        assert compare("王伟", "王伟 王伟").level == "CONFLICT"
    finally:
        samename.FEATURES["doubled_cjk"] = True


def test_block():
    nm = Names(sorted({x for p in SAME + APART for x in p}))
    cls = lambda ps: [CLASSES[r[0]] for r in nm.pairs(nm.ids([a for a, _ in ps]), nm.ids([b for _, b in ps]), threads=1)]
    acc = {"FULL", "INI2", "INI1", "INI1P", "SUR"}
    assert all(c in acc for c in cls(SAME)) and not any(c in acc for c in cls(APART))
