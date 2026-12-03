"""Cantonese / Hokkien gates (samename.dialect), oxjob #2844: cases from the judged faculty lists and set X."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from samename import dialect  # noqa: E402


def test_han_latin():
    assert dialect.han_latin("冯颖匡", "Ivan W.H. Fung") == ("VARIANT", "cantonese")
    assert dialect.han_latin("梁浩鋒", "Ho-fung Leung") == ("VARIANT", "cantonese")
    assert dialect.han_latin("陳大文", "Tai Man Chan") == ("TYPO", "cantonese")      # every word is valid pinyin
    assert dialect.han_latin("王宏远", "Wang Hongyuan")[0] == "MANDARIN"
    # Mandarin first: a pinyin seat on the byline blocks the dialect reading of another seat
    assert dialect.han_latin("鄭永齊", "W C Tseng", byline=["Yongqi Zheng"]) == (None, None)
    assert dialect.han_latin("陳嘉庚", "Tan Kah Kee") == ("VARIANT", "hokkien")
    assert dialect.han_latin("许文荣", "Boon Eng Khor") == ("VARIANT", "hokkien")          # simplified chars, Penang Khor
    assert dialect.han_latin("沈佳颖", "Jiaying Sim") == ("VARIANT", "hokkien+pinyin")      # mixed: Hokkien Sim + pinyin
    assert dialect.han_latin("陳潔瑜", "Kit Yu Karen Chan") == ("VARIANT", "cantonese")    # Western name in the middle


def test_latin_surnames():
    assert dialect.latin_surnames("wong", "huang", {"country": "HK"}, {}) == "VARIANT"   # 黃: Wong is not pinyin
    assert dialect.latin_surnames("wong", "huang", {"country": "CN"}, {"country": "US"}) is None   # no place
    assert dialect.latin_surnames("chan", "chen", {"country": "HK"}, {}) is None         # both valid pinyin
    assert dialect.latin_surnames("wang", "huang", {"country": "HK"}, {}) is None       # both pinyin
