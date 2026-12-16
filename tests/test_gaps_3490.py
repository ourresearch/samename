"""#2844 / #3490 gaps: names on faculty lists that samename rejected but are one name (Opus-judged), and guards.
Switches given_typo, truncated, taiwan_latin, camel_caps, connector_join, encoding_damage, weak_short_forms
(#2844 EXPLORE § 26)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import samename  # noqa: E402
from samename import RANK, compare  # noqa: E402

ACCEPT = [
    ("Phaneendra K. Yalavarthy", "Phaneedra K. Yalavarthy", "given_typo"),
    ("Govindsamy Bala", "Govindswamy Bala", "given_typo"),
    ("Ayiguzali Tuluhong", "Ayiguzhali Tuluhong", "given_typo"),
    ("WANG Jianping", "Wang Jian-pin", "truncated"),
    ("TANG Shuoning", "Tang Shuo-nin", "truncated"),
    ("曹海锦", "Cao Hai-ji", "truncated"),
    ("Zhang Zhiwei", "Chih-Wei Chang", "taiwan_latin"),
    ("Lai Nianzhu", "Nien-Chu Lai", "taiwan_latin"),
    ("Li Bowei", "Po-Wei Lee", "taiwan_latin"),
    ("Chang, Chih-Wei", "Zhiwei Zhang", "taiwan_latin"),
    ("侯万国", "WanGuoHOU", "camel_caps"),
    ("Hou Wanguo", "WanGuoHOU", "camel_caps"),
    ("Anwarulhaq Ali Shah", "Anwar-ul-Haq Ali Shah", "connector_join"),
    ("Wafaa Abdelghany", "Wafaa Abd El-Ghany", "connector_join"),
    ("Mirosław Antoni Czarnecki", "Miros?aw A. Czarnecki", "encoding_damage"),
    ("Kurt Wüthrich", "Kurt W�thrich", "encoding_damage"),
    ("Chris Brzuska", "Christina Brzuska", "weak_short_forms"),
]
REJECT = [
    ("Wang Jian", "Wang Jiang"),               # a lost last letter without a hyphenated word: two names
    ("Zhao, Hua", "Zhao, Hu"),
    ("卢振明", "Lu Zhen"),                      # whole syllable cut (truncated_syllable off: Opus 0 / 50 one name)
    ("Zhen Lu", "Zhenming Lu"),
    ("Sangwoo Lee", "Sungwoo Lee"),            # two Korean syllable pairs
    ("Brijesh Kumar", "Brajesh Kumar"),        # 7 letters: under the typo length
    ("Christian Meyer", "Christina Meyer"),    # edit at the end
    ("Francesca de Blasio", "Francesco de Blasio"),   # glued words are not typo candidates
    ("Xiangyang Li", "Xiangrong Li"),
    ("Ming-Ta Lee", "Ming-An Lee"),            # Wade-Giles reading only with a part left out
    ("Ruyi Li", "Rui Li"),
    ("Ada Smith", "Adam Smith"),               # clipped short forms of 4+ letters only
    ("Riccio, Michel, 1445-1515", "Riccio, Michele"),
]


def test_accept():
    for a, b, sw in ACCEPT:
        r = compare(a, b)
        assert RANK[r.level] <= RANK["COMPATIBLE"], (a, b, r)


def test_reject():
    for a, b in REJECT:
        r = compare(a, b)
        assert RANK[r.level] > RANK["COMPATIBLE"], (a, b, r)


def test_each_switch_off():
    for a, b, sw in ACCEPT:
        old = samename.FEATURES[sw]
        try:
            samename.FEATURES[sw] = False
            r = compare(a, b)
            assert RANK[r.level] > RANK["COMPATIBLE"], (sw, a, b, r)
        finally:
            samename.FEATURES[sw] = old
