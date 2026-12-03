"""Known Han <-> Latin names through the Cantonese and Hokkien tables (oxjob #2844). Public figures' names only."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../build"))
from attest import han_latin_fit  # noqa: E402

CASES = [  # (Han, Latin, system that must fit, system that must not)
    ("陳大文", "Tai Man Chan", "cantonese", "pinyin"),       # the Hong Kong placeholder name
    ("張學友", "Jacky Hok-yau Cheung", None, None),         # English given name first: not a pure fit, skipped below
    ("張學友", "Cheung Hok Yau", "cantonese", "pinyin"),
    ("李嘉誠", "Li Ka-shing", "cantonese", "pinyin"),
    ("陳嘉庚", "Tan Kah Kee", "hokkien", "pinyin"),
    ("林文慶", "Lim Boon Keng", "hokkien", "pinyin"),
    ("黃廷方", "Ng Teng Fong", None, None),                # mixed dialects (Hokkien Ng Teng + Cantonese-style Fong): needs a mixed fit, not yet
    ("陳嘉庚", "Chen Jiageng", "pinyin", "hokkien"),
    ("周潤發", "Chow Yun-fat", "cantonese", "pinyin"),
]


def test_cases():
    bad = []
    for han, lat, yes, no in CASES:
        if yes is None:
            continue
        if not han_latin_fit(han, lat, yes):
            bad.append(f"{han} / {lat}: {yes} should fit")
        if no and han_latin_fit(han, lat, no):
            bad.append(f"{han} / {lat}: {no} should not fit")
    assert not bad, bad


if __name__ == "__main__":
    for han, lat, yes, no in CASES:
        print(han, lat, {s: bool(han_latin_fit(han, lat, s)) for s in ("pinyin", "cantonese", "hokkien")})
