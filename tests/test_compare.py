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
    ("高橋 聡明", "Toshiaki Takahashi", "VARIANT"),                    # Japanese name reading (JMnedict)
    ("神野藤 義徳", "カンノト ヨシノリ", "VARIANT"),                      # kanji vs katakana (#2709)
    ("家﨑萌", "Moe Iezaki", "VARIANT"),                              # variant kanji 﨑 = 崎
    ("田中健一", "K. Tanaka", "COMPATIBLE"),
    ("田中健一", "Kenji Tanaka", "CONFLICT"),
    ("佐藤 花子", "Hanako Suzuki", "DIFFERENT"),
    # crawler / award parity, judged (#2844 EXPLORE § 12)
    ("Alexey Spirin", "Semyon A. Spirin", "CONFLICT"),              # a middle initial matched the given name
    ("Ekaterina Lukbanova", "E. A. Lukbanova", "COMPATIBLE"),
    ("DR NIKHIL KUMAR SONI", "Nikhil Kumar Soni", "FOLD_EQUAL"),     # titles
    ("Abdullah Alassaf", "Abdullah Al-Assaf", "FOLD_EQUAL"),         # joined surname
    ("Maite Liz-Otero", "Maite Liz", "COMPATIBLE"),                 # second surname left out
    ("Diego Useche Reyes", "Diego H Useche", "COMPATIBLE"),
    ("Chengzhi Lyu", "Chengzhi Lv", "VARIANT"),                      # 吕
    ("Zuzana Havlíková (Linhartová)", "Linhartová, Zuzana", "FOLD_EQUAL"),
    ("HAE RIM KIM", "Haerim Kim", "FOLD_EQUAL"),
    ("Elisabeth-Jane Milne", "EJ Milne", "COMPATIBLE"),             # capital initials
    ("Chen Chen", "C. Chen", "COMPATIBLE"),
    ("Qian Lu", "Lu, Quan", "CONFLICT"),                            # two pinyin surnames are not a typo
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
