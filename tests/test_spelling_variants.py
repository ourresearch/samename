"""oxjob #3500: given-name spelling / romanization variants (switches chain_families, greek_romanization).
Cases from #3491's judged cards and #2844's P_m20 / N_m50 pairs; levels with the switches on, and today's answers
with them off."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import samename  # noqa: E402
from samename import RANK, compare  # noqa: E402

NEW = ("chain_families", "greek_romanization")

SAME = [   # one name: accepted with the switches on
    ("Emmanouel Alexopoulos", "EMMANOUIL ALEXOPOULOS"),            # #3491 card 171: Greek eta e / i (ALA-LC / ELOT 743)
    ("Κωνσταντίνου, Ευστάθιος", "Efstathios Konstantinou"),       # #3491 card 128: ευ eu / ef
    ("Eustathios Konstantinou", "Efstathios Konstantinou"),
    ("Arcady Soloviev", "Arkadiy Soloviev"),                       # #3491 card 32: spelling c/k + Cyrillic iy/y
    ("Demitrios Dedousis", "Demetrios Dedousis"),                  # P_m20
    ("Konstadina D. Kourou", "Konstantina Kourou"),                # ντ d / nt
    ("Haralabos P. Kalofonos", "Charalambos Kalophonos"),          # χ h / ch, μπ b / mb, φ f / ph
    ("Irene Chaidi", "Irini Chaidi"),                              # ει i / ei, η e / i
    ("Victoriya A. Ryzhova", "Viktoria A. Ryzhova"),               # spelling c/k + Cyrillic iy
    ("Kirill Degtyarev", "Kyryl Degtyarev"),
    ("Aleksii Tsapko", "Alexey Tsapko"),
    ("Ahmed Shawky", "Ahmed Shawqi"),
]

DIFFERENT = [   # stay not accepted with the switches on
    ("Mingling Fang", "Mingliang Fang"),     # pinyin guard holds (Nick, 4 Dec: looks just like Qian / Qin)
    ("Qian Wang", "Qin Wang"),
    ("Xiangyang Li", "Xiangrong Li"),
    ("Tatsuya Ito", "Takuya Ito"),           # N_m50: ts -> c -> k must not chain; Japanese names not chained
    ("Chih-Cheng Lai", "Chi-Cheng Lai"),     # Wade-Giles chih / chi are two syllables (blind judge: UNSURE on all 10)
    ("Maria Pappas", "Marina Pappas"),
    ("Janet Smith", "Janis Smith"),
    ("Luca Rossi", "Laura Rossi"),
    ("Francesco Bianchi", "Francesca Bianchi"),
    ("Seong Kim", "Seung Kim"),              # 성 / 승
    ("Tae-Hoon Kim", "Daehoon Kim"),         # N_m50 co-authors: no Korean syllable rule
]


@pytest.fixture
def switches_on():
    old = {k: samename.FEATURES[k] for k in NEW}
    for k in NEW:
        samename.FEATURES[k] = True
    yield
    samename.FEATURES.update(old)


@pytest.mark.parametrize("a,b", SAME)
def test_same(a, b, switches_on):
    r = compare(a, b)
    assert RANK[r.level] <= RANK["COMPATIBLE"], (a, b, r)


@pytest.mark.parametrize("a,b", DIFFERENT)
def test_different(a, b, switches_on):
    r = compare(a, b)
    assert RANK[r.level] > RANK["COMPATIBLE"], (a, b, r)


def test_greek_table_rows():
    assert samename._greek("emmanouel", "emmanouil") == "εμμανουηλ"
    assert samename._greek("ioannis", "ioannes")
    assert samename._greek("maria", "marina") is None
