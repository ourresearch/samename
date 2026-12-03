"""samename.compare on judged and hand cases from #2597, #2186, #2579, #1893 and #2844 (expected level, or a set of
acceptable levels)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from samename import compare  # noqa: E402

CASES = [
    ("Wei Wang", "Wang, Wei", "FOLD_EQUAL"),
    ("Inês Silva", "Ines Silva", "FOLD_EQUAL"),                       # #2597 judged loss Inez / Inês was a fold gap
    ("Valentı́n Fuster", "Valentín Fuster", {"FOLD_EQUAL"}),          # #2106 decomposed accent + dotless i
    ("Khilola Alimova", "Alimova, Xilola", "VARIANT"),               # #2597 origin case
    ("Xiangyang Zhang", "Xiangrong Zhang", "CONFLICT"),              # #2597: two people (W2738200303)
    ("Zhang Wei", "Zhang Wen", "CONFLICT"),
    ("Jordi García", "Jorge García", "VARIANT"),
    ("Chris Brown", "Christopher Brown", "VARIANT"),
    ("Dmitry Ivanov", "Dmitrii Ivanov", "VARIANT"),
    ("Minbiao Ji", "Min-Biao Ji", "FOLD_EQUAL"),                      # #2579: joined = split given names
    ("J. Smith", "John Smith", "COMPATIBLE"),
    ("Smith", "John Smith", "SURNAME_ONLY"),
    ("John A. Smith", "John B. Smith", "CONFLICT"),
    ("Peter Jones", "Paul Jones", "CONFLICT"),
    ("Peter Jones", "Peter Smith", "DIFFERENT"),
    ("Schmidt, Hans", "Schmid, Hans", "TYPO"),                       # #1893 surname one edit
    ("Liu H.", "Liu X.", "CONFLICT"),
    ("S. Rakhmonov", "S. Raxmonov", "VARIANT"),
    ("Кулик, Ірина Володимирівна", "Кулик, Ирина Владимировна", "VARIANT"),   # #2186
    ("Кулик Ірина", "Kulyk, Iryna V.", "VARIANT"),
    ("Кулик Сабіна", "Кулик Галина", {"CONFLICT", "DIFFERENT"}),
    ("冯颖匡", "Ivan W.H. Fung", "COMPATIBLE"),                       # #2844 faculty list, Cantonese; given as initials
    ("鄂维南", "Weinan E", "VARIANT"),                                # one-letter surname (#2579 parity, judged same)
    ("吴俊俊", "JunjunWu", "VARIANT"),                                # camelCase join
    ("徐海清", "Haiqing Xu Haiqing Xu", "VARIANT"),                  # name printed twice
    ("吕浩", "L&uuml; Hao", "VARIANT"),                              # HTML entity
    ("赵宗保", "Zongbao K. Zhao", "VARIANT"),                         # one spare Western initial
    ("石琴琴", "Q. Shi", "COMPATIBLE"),
    ("张璋", "Mengjin Zhang", "CONFLICT"),
    ("史新田", "新田 史", "FOLD_EQUAL"),
    ("王宏远", "Wang Hongyuan", "VARIANT"),
    ("吴慧盈", "Huiying Goh", {"VARIANT", "TYPO"}),                   # Singapore: Hokkien surname + pinyin
    ("Mohammed Ali", "Muhammad Ali", "VARIANT"),
]


def test_cases():
    bad = []
    for a, b, want in CASES:
        got = compare(a, b).level
        ok = got in want if isinstance(want, set) else got == want
        if not ok:
            bad.append(f"{a} / {b}: {got}, want {want}")
    assert not bad, bad
