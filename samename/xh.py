"""x / kh / h: one letter of Cyrillic-script and Central Asian names written three ways (oxjob #2844).

Cyrillic х (and Uzbek / Azerbaijani Latin x) is spelled x, kh or h in Latin bylines: Uzbek Latin writes x (Xilola,
Raximova), Russian-based romanization kh (Khilola, Rakhimova), popular spellings h (Rahimova); some Russian and Ukrainian
bylines also write х as x (Kalabuxin, Menshix). #2597 already joins x / kh (TK01) and inner kh / h (CY04); this rule
covers x / h and gates all three, because the letters are not interchangeable elsewhere: pinyin Xu / Hu and Xuan / Huan
are different names, and bare initials H. / X. are usually two people.

Rule (measured on OpenAlex, #2844 EXPLORE § 4-5):
  - both parts are full name parts (3+ letters, with a vowel), equal once x, kh and h are made one letter; at least one differing
    part has an x (Khislat Khaydarov / Xislat Haydarov); kh / h with no x anywhere only at VARIANT strength
    (Vietnamese Khanh / Hanh are different names);
  - never when both parts are valid Hanyu Pinyin (#2597 PY0);
  - only when the name looks Central Asian or Cyrillic-origin (origin_shape) or the seat is in that region
    (origin_place). Without that signal Opus judged 53 of 100 joins different names (Rex / Reh, Waxman / Wahman,
    Xin / Hin), so the rule does not fire.
"""
import re

from .text import fold, is_pinyin, tokens

UZ_LETTERS = re.compile(r"[og][\'ʻ‘’`ʼ]", re.I)                          # Uzbek o‘ g‘ (Oʻzbek, Gʻulom)
UZ_TOKENS = {"qizi", "kizi", "qyzy", "ogli", "ugli", "ugly", "uly", "uli", "ogly"}
GIVEN_ENDINGS = ("jon", "bek", "boy", "nisa", "bonu", "iddin", "ullo", "ulla")
LONG_GIVEN_ENDINGS = ("xon", "khon")          # Uzbek -xon on 7+ letters (Shamsiyaxon); Maxon, Nixon, Dixon are not
SURNAME_ENDINGS = ("ov", "ova", "ev", "eva", "yev", "yeva", "iev", "ieva", "sky", "skiy", "skii", "skaya", "enko",
                   "chuk", "yuk", "vich", "ovna", "evna", "ikh", "ykh", "ix", "yx", "in", "ina")
REGION = {"UZ", "TJ", "KZ", "KG", "TM", "AZ", "RU", "UA", "BY"}
PLACES = re.compile(r"uzbek|o.zbek|tashkent|toshkent|samarkand|samarqand|fergana|farg.ona|andijan|andijon|namangan|"
                    r"bukhara|buxoro|nukus|karakalpak|qoraqalpo|termez|termiz|urgench|urganch|jizzakh|jizzax|navoi|"
                    r"navoiy|qarshi|karshi|gulistan|tajik|dushanbe|khujand|azerbaijan|baku|kazakh|almaty|astana|"
                    r"bishkek|kyrgyz|turkmen|ashgabat", re.I)


def key(t):
    return re.sub(r"kh|x|h", "H", t)


def origin_shape(name):
    """the printed name looks Central Asian or Cyrillic-origin"""
    if UZ_LETTERS.search(name or ""):
        return True
    for t in tokens(name):
        if t in UZ_TOKENS:
            return True
        if len(t) >= 5 and not is_pinyin(t):
            if t.endswith(GIVEN_ENDINGS) or (len(t) >= 7 and t.endswith(LONG_GIVEN_ENDINGS)):
                return True
            if len(t) >= 6 and t.endswith(SURNAME_ENDINGS):          # Sedykh, Menshikh; not Daikh
                return True
            if t.endswith(("ov", "ova", "ev", "eva")):
                return True
    return False


def origin_place(hints):
    hints = hints or {}
    return (hints.get("country") or "").upper() in REGION or bool(PLACES.search(hints.get("affiliation") or ""))


def token_pair(ta, tb):
    """'x' if two folded tokens differ only by x / kh / h with an x, 'kh' if only by kh / h; None otherwise.
    Full parts only (2+ letters); never two valid pinyin parts."""
    if ta == tb or key(ta) != key(tb) or (is_pinyin(ta) and is_pinyin(tb)):
        return None
    if min(len(ta), len(tb)) < 3 or not (re.search("[aeiouy]", ta) and re.search("[aeiouy]", tb)):
        return None                                   # run-together initials (ZX / ZH) are not name parts
    return "x" if "x" in ta + tb else "kh"


def compare(name_a, name_b, hints_a=None, hints_b=None):
    """'VARIANT' if the two names differ only by gated x / kh / h swaps (every other token equal after fold),
    else None. Used on its own for measurement; compare() in __init__ will call token_pair() inside the full alignment."""
    ta, tb = tokens(name_a), tokens(name_b)
    oa = [t for t in ta if t not in tb]
    ob = [t for t in tb if t not in ta]
    if not oa or len(oa) != len(ob):
        return None
    used, kinds = set(), set()
    for t in oa:
        hit = next((j for j, u in enumerate(ob) if j not in used and token_pair(t, u)), None)
        if hit is None:
            return None
        used.add(hit)
        kinds.add(token_pair(t, ob[hit]))
    signal = (origin_shape(name_a) or origin_shape(name_b) or origin_place(hints_a) or origin_place(hints_b))
    return "VARIANT" if signal else None      # without an origin signal Opus judged 53 of 100 joins different (#2844 § 5)
