"""#3973: Japanese names printed given name first (徹 田中) against a Latin name with initials (T. Tanaka); switch
japanese_given_first."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import samename  # noqa: E402
from samename import compare  # noqa: E402

INITIALS = [
    ("徹 田中", "T. Tanaka"), ("孝志 皆川", "T Minagawa"), ("義章 加藤", "Y. Kato"), ("和重 菅原", "K Sugawara"),
    ("久尚 柘植", "H. Tsuge"), ("健司 松永", "K Matsunaga"), ("功 高橋", "I. Takahashi"), ("朋子 中川", "T. Nakagawa"),
    ("健治 瀧", "K. Taki"), ("繁 岡田", "S. Okada"), ("浩太 澤田", "K Sawada"), ("茂 須藤", "S. Sudo"),
    ("健一 林", "K. Hayashi"), ("徹　田中", "Tanaka, T."),
]
ALREADY = [("田中 徹", "T. Tanaka", "COMPATIBLE"), ("田中徹", "T. Tanaka", "COMPATIBLE"), ("徹 田中", "Toru Tanaka", "VARIANT"),
           ("田中, 徹", "T. Tanaka", "COMPATIBLE"), ("加藤 義章", "K. Kato", "CONFLICT")]
CONFLICT = [("義章 加藤", "K. Kato"), ("徹 田中", "S. Tanaka"), ("徹 田中", "Kenji Tanaka")]
REJECT = [
    ("徹 田中", "T. Nakamura"),
    ("本山 智博", "M Tomohiro"),      # surname first; Tomohiro is the given name
    ("大浦 信行", "O. Nobuyuki"),
    ("佳 王", "K. Oh"),                # Chinese names through a Japanese reading
    ("佳 王", "K L Wan"),
    ("飞 陈", "F.H.Y. Chan"),
    ("徹, 田中", "T. Tanaka"),         # a comma says which part is the surname
]


def test_initials_given_first():
    for a, b in INITIALS:
        assert compare(a, b).level == compare(b, a).level == "COMPATIBLE", (a, b, compare(a, b))


def test_unchanged():
    for a, b, lv in ALREADY:
        assert compare(a, b).level == lv, (a, b, compare(a, b))


def test_wrong_given_name_is_conflict():
    for a, b in CONFLICT:
        assert compare(a, b).level == "CONFLICT", (a, b, compare(a, b))


def test_reject():
    for a, b in REJECT:
        assert compare(a, b).level in ("CONFLICT", "DIFFERENT"), (a, b, compare(a, b))


def test_switch_off():
    samename.FEATURES["japanese_given_first"] = False
    try:
        for a, b in INITIALS + CONFLICT:
            assert compare(a, b).level == "DIFFERENT", (a, b, compare(a, b))
    finally:
        samename.FEATURES["japanese_given_first"] = True
