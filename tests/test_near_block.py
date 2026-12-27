"""#3972: near misses, agreement, the gap fixes and the compiled matcher."""
import pytest
from samename import compare
NEAR = [("Dierdre Shaw", "Deirdre Shaw", "typo"), ("Michael C. Coplan", "M. A. Coplan", "middle"), ("W.S. Cunningham", "Streit Cunningham", "middle"),
        ("Raquel Suriá Martínez", "Raquel Martínez-García", "extra"), ("Libin Yun", "Libing Yun", "pinyin"), ("Katelyn Brenneman", "Katelyn Vendrely", "surname"),
        ("顾仁华", "顾任华", "han"), ("J. Smith", "K. Smith", None), ("John Smith", "James Smith", None), ("Li Wang", "Li Zhang", None)]
SAME = [("Yu. V. Oliinyk", "Y. V. Oliinyk"), ("Alexey Yu. Vavilov", "A.Yu. Vavilov"), ("髙橋 秀誠", "秀誠 高橋"), ("斎藤豊和", "齋藤 豊和"), ("王伟", "王偉"),
        ("ゆきこ 渡邉", "渡邉, ゆきこ"), ("Engin GÃ¼rlevik", "Engin Gürlevik"), ("Enticott Jc", "Joanne Enticott"), ("Jin′e Xu", "Jin'e Xu")]


@pytest.mark.parametrize("a,b,want", NEAR)
def test_near(a, b, want):
    r = compare(a, b)
    assert r.level in ("CONFLICT", "DIFFERENT") and r.near == want, r


@pytest.mark.parametrize("a,b", SAME)
def test_accept(a, b):
    assert compare(a, b).level not in ("CONFLICT", "DIFFERENT")


def test_agreed():
    assert compare("J. Smith", "J. Smith").agreed == ("INITIALS", 1, 1)
    assert compare("Y. Kim", "Young Kim").agreed == ("INITIALS", 1, 1)
    assert compare("Wei Zhang", "Zhang, Wei").agreed[0] == "FULL"


def test_block():
    from samename.block import CLASSES, Names
    c = [("Wei Zhang", "Zhang, Wei", "FULL"), ("J. Smith", "John Smith", "INI1P"), ("J. Smith", "J. Smith", "INI1"), ("J. A. Smith", "John A. Smith", "INI2"),
         ("J. Smith", "K. Smith", "none"), ("John Smith", "James Smith", "none"), ("宇津木, 奈美子", "Namiko Utsugi", "FULL"), ("修次 田村", "S. Tamura", "INI1P"),
         ("김현주", "Hyun-ju Kim", "FULL"), ("CE Cooke", "Catherine E Cooke", "INI2"), ("Г. Тарасюк", "H. Tarasiuk", "INI1"), ("王伟", "王偉", "FULL"), ("Y. Kim", "Young Kim", "INI1P"),
         ("Phuong Thao Do", "Thao Phuong Do", "FULL"), ("Dierdre Shaw", "Deirdre Shaw", "typo"), ("Michael C. Coplan", "M. A. Coplan", "middle"), ("Bob Jones", "Robert Jones", "FULL")]
    c += [(b, a, w) for a, b, w in c]
    nm = Names(sorted({x for a, b, _ in c for x in (a, b)}))
    got = [CLASSES[k] for k in nm.pairs(nm.ids(a for a, _, _ in c), nm.ids(b for _, b, _ in c), 1)[:, 0]]
    assert got == [w for _, _, w in c], [(x, g) for x, g in zip(c, got) if x[2] != g]


def test_block_read_again():
    """#3972: Mc is no pair of initials, WA beside Saka is, both directions agree, a role before the name is no name"""
    from samename.block import CLASSES, Names
    c = [("A M McNamara", "A.M. MCNAMARA", "INI2"), ("J.K. McDougall", "James K Mcdougall", "INI2"), ("WA Saka", "Waidi Adeoye Saka", "INI2"), ("J S Butel", "Principal Investigator: Butel, Janet", "INI1P")]
    c += [(b, a, w) for a, b, w in c]
    nm = Names(sorted({x for a, b, _ in c for x in (a, b)}))
    assert [CLASSES[k] for k in nm.pairs(nm.ids(a for a, _, _ in c), nm.ids(b for _, b, _ in c), 1)[:, 0]] == [w for _, _, w in c]
