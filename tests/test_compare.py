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
    # Korean (Hangul and Hanja; #2844 EXPLORE § 14)
    ("韓光勲", "Kwanghoon Han", "VARIANT"),
    ("김광훈", "Kwang-Hoon Kim", "VARIANT"),
    ("김광훈", "金光勳", "VARIANT"),
    ("이민호", "Minho Lee", "VARIANT"),
    ("김세영", "Seyoung Kim", "VARIANT"),                            # 영 as Young
    ("김태희", "Taehee Kim", "VARIANT"),                             # 희 as Hee
    ("최수진", "S.J. Choi", "COMPATIBLE"),
    ("김광훈", "Kwangho Kim", "CONFLICT"),
    # any reading of a kanji / Han character (Nick, 3 Dec 2026)
    ("山下 真", "Makoto Yamashita", "VARIANT"),
    ("山下 真", "Shin Yamashita", "VARIANT"),
    ("王长志", "Chang Zhi Wang", "VARIANT"),                          # 长 chang / zhang (#2579)
    # middle-name typos: one letter or an OCR confusion, never the first given name
    ("Juan Carlos Hernandez Lopez", "Juan Carlos Hemandez Lopez", "TYPO"),
    ("Maria Lucia Silva", "Maria Luiza Silva", "CONFLICT"),
    ("Márcio Chaves da Silva", "Márcia Chaves da Silva", "CONFLICT"),       # gendered first names, not a typo
    ("Le Thi Huong", "Le Thi Hong Van", "CONFLICT"),                        # Vietnamese: the name after Thi is the first
    # failure review fixes (#2844 EXPLORE § 16)
    ("yanbin liu", "Yan-Bin Liu", "FOLD_EQUAL"),                            # "bin" is a syllable here, not Malay bin
    ("Rashmi Chaudhary", "Rashmi Choudhary", "TYPO"),
    ("Horbachova Oleksandra", "Alexandra Gorbachova", "VARIANT"),          # Ukrainian h / g, Ukrainian / Russian form
    ("Mykola Shevchenko", "Nikolai Shevchenko", "VARIANT"),
    ("Dorothy Bishop", "D. Tim Bishop", "CONFLICT"),                        # an initial explains Dorothy, Tim is left
    ("Jeong Wook Kang", "J. S. Kang", "CONFLICT"),
    ("Jeong Wook Kang", "J. W. Kang", "COMPATIBLE"),
    ("In-Kyung Sung", "Kyung E Sung", "CONFLICT"),
    ("Muhammet Şahal", "Sahal M. Wali", "CONFLICT"),                       # Wali is the other name's surname
    ("Humaizi Humaizi", "Humaizi", "FOLD_EQUAL"),                          # a single name printed twice
    ("Diego Useche Reyes", "Diego H Useche", "COMPATIBLE"),
    ("John Smith", "John Robert Smith", "COMPATIBLE"),
    # Arabic script (#2844 EXPLORE § 18)
    ("محمد علي", "Mohamed Ali", "VARIANT"),
    ("محمد علي", "Muhammad Ali", "VARIANT"),
    ("أحمد خالد عواد", "Ahmed Awad", "COMPATIBLE"),                  # the father's name left out
    ("حامد عواد", "Ahmed Awad", "CONFLICT"),                          # Hamid is not Ahmed
    ("محمود", "Mohamed", "DIFFERENT"),                                # Mahmoud is not Mohamed
    ("محمود محمد محمود سليمان", "Mohamed Soliman", "CONFLICT"),      # Mohamed is the father; the first name is missing
    ("عبد الرحمن الرامي", "Abderrahmane Errami", "VARIANT"),          # article assimilated (sun letters)
    ("سليمة بن عبد السلام", "salima benabdesselam", "VARIANT"),
    ("ابوالفضل عبدالهی پور", "Abolfazl Abdollahipour", "VARIANT"),    # Persian
    ("د.رشا ابراهيم خليل", "rasha khaleel", "COMPATIBLE"),            # title stripped
    ("王宏远", "Wang Hongyuan", "VARIANT"),
    ("吴慧盈", "Huiying Goh", {"VARIANT", "TYPO"}),                   # Singapore: Hokkien surname + pinyin
    ("Mohammed Ali", "Muhammad Ali", "VARIANT"),
    # Palladius: Chinese names in Cyrillic (EXPLORE § 22)
    ("Ма Цзиньюй", "Ma Jinyu", "VARIANT"),
    ("Ма Цзиньюй", "Ma Jianguo", "CONFLICT"),
    # public first-name tables: ORCID other names, JRC-Names, Wikidata, nicknames, with lift / co-author filters (EXPLORE § 22)
    ("Margaret Hill", "Peggy Hill", "VARIANT"),
    ("Vassilis Kalantzis", "Vasileios Kalantzis", "VARIANT"),
    ("Koos De Villiers", "Jacobus M. de Villiers", "COMPATIBLE"),
    ("Paul Jones", "Richard Jones", "CONFLICT"),                      # two given names of one person, not variants (lift < 1)
    ("Maria Silva", "Mario Silva", "CONFLICT"),                       # co-authors print both: two people
    ("Mahmoud Hassan", "Mohammed Hassan", "CONFLICT"),                # JRC-Names alone is not enough
    # đ as dj / gj, Ð for Đ, capitals folded (EXPLORE § 24)
    ("Đurđević-Milošević, Dragica", "Dragica Djurdjevic-Milosevic", "FOLD_EQUAL"),
    ("Đuro Szabo", "Gjuro Szabo", "FOLD_EQUAL"),
    ("Ђорђе Петровић", "Djordje Petrovic", "FOLD_EQUAL"),
    ("Novak Đoković", "Novak Jokovic", "CONFLICT"),
    ("Marija Đukić", "Marija Ðukić", "FOLD_EQUAL"),
    ("ÆSA LARSEN", "Aesa Larsen", "FOLD_EQUAL"),
    # switches validated on the gold set (EXPLORE § 23)
    ("Di Wu", "H Wu", "CONFLICT"),                                    # particle_rule: Di is a given name here
    ("El-Sayed Negim", "E.-S. Negim", "COMPATIBLE"),
    ("Margaritopoulos Ioannis", "Ioannis Margaritopolous", "TYPO"),   # vowel_surname
    ("Wei Zhang", "Wei Zheng", "CONFLICT"),                           # vowel_surname: not for two pinyin surnames
    ("Diego Lopez", "D. A. López-Santander", "COMPATIBLE"),          # shortened_double
    ("Sherri Lynn Christian", "S. L. Christian", "COMPATIBLE"),       # last_word_surname
    ("Yulia Petrova", "Ju. Petrova", "COMPATIBLE"),                   # variant_initials
    ("Julia Petrova", "Y. Petrova", "COMPATIBLE"),
    ("Hanyang Liu", "H W Liu", "CONFLICT"),                           # syllable_initials: han + yang
    ("Hanyang Liu", "H Y Liu", "COMPATIBLE"),
    ("Ömer Çimen", "O Çimen", "COMPATIBLE"),                          # initials compared without accents (Nick)
]


def test_cases():
    bad = []
    for a, b, want in CASES:
        got = compare(a, b).level
        ok = got in want if isinstance(want, set) else got == want
        if not ok:
            bad.append(f"{a} / {b}: {got}, want {want}")
    assert not bad, bad
