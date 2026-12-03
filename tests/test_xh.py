"""x / kh / h rule (samename.xh), cases from #2844's judged pairs and #2597 / Casey's Uzbek examples."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from samename import xh  # noqa: E402

JOIN = [
    ("Khilola Alimova", "Alimova, Xilola", None),
    ("Gulhayo Ilhomjon qizi Otaboyeva", "Gulxayo Ilxomjon qizi Otaboyeva", None),
    ("Shahnoza Umarova", "Shaxnoza Umarova", None),
    ("Khislat Khaydarov", "Xislat Haydarov", None),
    ("Yu. Kalabukhin", "Yu. Kalabuxin", None),
    ("Victor N. Khrustalev", "Victor N. Xrustalev", None),
    ("Farrukh Fayziev", "Farrux Fayziev", None),
    ("Rahbar Xalikova", "Raxbar Xalikova", None),
    ("Muhriddin Qodirov", "Muxriddin Qodirov", None),
    ("Sabohat Eshmetova", "Saboxat Eshmetova", {"country": "UZ"}),
]
KEEP_APART = [
    ("Liu H.", "Liu X."), ("XF Wang", "HF Wang"), ("Zhao ZX", "Zhao Zh"),      # initials
    ("Huan Wang", "Xuan Wang"), ("Guo-hua HU", "Guo-hua XU"),                 # two valid pinyin
    ("Douglas Rex", "Douglas Reh"), ("Michael Wahman", "Michael Waxman"),       # no origin signal
    ("S. MAXON", "S. Mahon"), ("NIXON", "Nihon"), ("S. Daix", "S. Daikh"),     # judged different, gated once
    ("Nguyen Xuan Ha", "Nguyen Xuan Kha"), ("Xuyen Thi Pham", "Huyen Thi Pham"),
    ("Tan Wan Xin", "Tan Wan Hin"),
]


def test_join():
    bad = [(a, b) for a, b, h in JOIN if xh.compare(a, b, h) != "VARIANT"]
    assert not bad, bad


def test_keep_apart():
    bad = [(a, b) for a, b in KEEP_APART if xh.compare(a, b)]
    assert not bad, bad
