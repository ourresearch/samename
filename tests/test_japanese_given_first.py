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


# Chinese and Korean names (switch han_given_first)
HAN_ACCEPT = [
    ("伟 王", "W. Wang"), ("立远 盛", "L.Y Sheng"), ("务远 潘", "W.Y. Pan"), ("呈霖 董", "C. Tung"), ("建军 杨", "YANG Jian-jun"),
    ("怡文 庞", "Y. Pang"), ("林 熊", "L. Xiong"), ("明华 欧阳", "M. Ouyang"), ("민수 김", "M. Kim"), ("민수 김", "M. S. Kim"),
    ("정현 원", "J. H. Won"),
]
HAN_REJECT = [
    ("王 伟", "W. Wei"),               # surname first: Wei is the given name
    ("耿 直", "G. Zhi"), ("陶 亮", "T. Liang"), ("윤 선우", "Y. Sunwoo"), ("阿部 新", "A. Shin"),
    ("伟 王", "W. Zhang"), ("伟 王", "L. Wang"), ("秉顺 张", "B. Y. Zhang"), ("민수 김", "J. Kim"), ("佳 王", "K. Oh"),
    ("晓先 王", "X. Yu"), ("雅静 王", "YU Ya-jing"),      # 王 is also read yu, but not as a surname
    ("中山 昌喜", "N. Akiyoshi"),      # Japanese, surname first
]


def test_han_given_first():
    for a, b in HAN_ACCEPT:
        assert compare(a, b).level == compare(b, a).level and compare(a, b).level in ("COMPATIBLE", "VARIANT"), (a, b, compare(a, b))


def test_han_reject():
    for a, b in HAN_REJECT:
        assert compare(a, b).level in ("CONFLICT", "DIFFERENT"), (a, b, compare(a, b))


def test_han_switch_off():
    samename.FEATURES["han_given_first"] = False
    try:
        for a, b in HAN_ACCEPT:
            assert compare(a, b).level in ("CONFLICT", "DIFFERENT"), (a, b, compare(a, b))
    finally:
        samename.FEATURES["han_given_first"] = True


# another reading of a surname character is not the surname (switch surname_misreadings)
MISREAD = [("王 晓先", "X. Yu"), ("王晓先", "X. Yu"), ("王 雅静", "YU Ya-jing"), ("王 雅玲", "Y. Yu"), ("任小苹", "Lin, Xiaoping"), ("方燕春", "Y. Wang"),
           ("叶树明", "S.M. XIE")]
SURNAMES_KEPT = [("王晓先", "X. Wang"), ("王晓先", "X. Wong"), ("葉 建德", "J. D. Ye"), ("葉 建德", "C. T. Yeh"), ("莊 俊融", "J. R. Zhuang"),
                 ("彭 慧萍", "Huiping Pang"), ("曾 志强", "Zhiqiang Zeng"), ("單 亞峰", "Y. Shan"), ("呂 俊毅", "J. Lu"), ("建德 葉", "J. D. Ye")]


def test_surname_misreadings():
    for a, b in MISREAD:
        assert compare(a, b).level in ("CONFLICT", "DIFFERENT"), (a, b, compare(a, b))
    samename.FEATURES["surname_misreadings"] = False
    try:
        for a, b in MISREAD:
            assert compare(a, b).level in ("COMPATIBLE", "VARIANT"), (a, b, compare(a, b))
    finally:
        samename.FEATURES["surname_misreadings"] = True


def test_surnames_kept():
    for a, b in SURNAMES_KEPT:
        assert compare(a, b).level in ("COMPATIBLE", "TYPO", "VARIANT"), (a, b, compare(a, b))
