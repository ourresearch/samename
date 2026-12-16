"""Generation marks (Jr., Sr., II, III ...; Portuguese Filho / Neto / Sobrinho; French fils / père), oxjob #3593.

Nick's rule (16 Dec 2026): "Jr./Sr. should be different names." compare() reads the marks off both names with split(),
compares the names without them, then compares the marks (compare_marks()).

A word counts as a mark only in a final position: the last word of the name or of a comma part ('Smith Jr., John',
'Smith, John, Jr.', 'Charles E. Jacobson, IV'), a hyphenated tail ('Riga-Junior', 'Luz-Jr'), or a parenthesised mark
('A. A. Chibilev (jr.)'); and only when at least two other name words remain, so 'Hansen, JR' and 'Zhu, Jr' stay
initials (J. R.), 'Mineharu Ii' keeps its Japanese surname Ii, and 'Carlos Junior' keeps the given name Junior.
Spellings that mean one mark: Jr / Jr. / JR / Jnr / Junior / Júnior / fils; Sr / Snr / Senior / père; II / 2nd;
III / 3rd; IV / 4th. Filho, Neto and Sobrinho are each their own mark. 'I' and 'V' are never marks (initials).
"""
import re
import unicodedata

CANON = {"jr": "JR", "jnr": "JR", "junior": "JR", "júnior": "JR", "fils": "JR",
         "sr": "SR", "snr": "SR", "senior": "SR", "père": "SR", "pere": "SR",
         "ii": "II", "2nd": "II", "iii": "III", "3rd": "III", "iv": "IV", "4th": "IV",
         "filho": "FILHO", "neto": "NETO", "sobrinho": "SOBRINHO"}
SHOW = {"JR": "Jr.", "SR": "Sr.", "II": "II", "III": "III", "IV": "IV", "FILHO": "Filho", "NETO": "Neto",
        "SOBRINHO": "Sobrinho"}
_ALT = "|".join(sorted(CANON, key=len, reverse=True))
_WORD = re.compile(r"(?i)(" + _ALT + r")\.?")
_TAIL = re.compile(r"(?i)(.*\w)[-‐‑–](" + _ALT + r")\.?")
_PAREN = re.compile(r"(?i)\(\s*(" + _ALT + r")\.?\s*\)")
_TITLE = re.compile(r"(?i)(prof|professor|dr|mr|mrs|ms|miss|sir|dame|rev|hon|assoc|asst|emeritus|phd|md|msc|mba)\.?")


def _mark(word):
    m = _WORD.fullmatch(word)
    return CANON[m.group(1).lower()] if m else None


def split(name):
    """(name without its generation marks, frozenset of canonical marks); the name unchanged when it has none"""
    s = unicodedata.normalize("NFC", name or "")
    if not re.search(r"(?i)(?<![^\W\d_])(" + _ALT + r")(?![^\W\d_])", s):
        return name, frozenset()
    s = _PAREN.sub(lambda m: " " + m.group(1) + " ", s)
    segs = s.split(",")
    found, out = [], []
    for i, seg in enumerate(segs):
        ws = seg.split()
        while ws:                                   # 'Roman CHMEL Jr. Jr.'
            k = _mark(ws[-1])
            if k and (len(ws) >= 2 or i > 0):       # a whole ', Jr.' part, never a leading 'Junior, José'
                found.append(k)
                ws = ws[:-1]
                continue
            t = _TAIL.fullmatch(ws[-1])
            if t:
                found.append(CANON[t.group(2).lower()])
                ws[-1] = t.group(1)
            break
        out.append(" ".join(ws))
    if not found:
        return name, frozenset()
    rest = [w for w in re.split(r"[\s,]+", " ".join(out)) if re.search(r"[^\W\d_]", w) and not _TITLE.fullmatch(w)]
    if len(rest) < 2:                               # 'Hansen, JR', 'Mineharu Ii', 'Carlos Junior'
        if not re.search(r"\b(JR|SR)\b", name) and re.search(r"(?i)(?<![^\W\d_])[js]r\.?(?![^\W\d_])", name):
            return re.sub(r"(?i)(?<![^\W\d_])[js]r\.?(?![^\W\d_])", " ", name), frozenset()   # 'Zhu, Jr': as before #3593
        return name, frozenset()
    return ", ".join(x.strip() for x in out if x.strip()), frozenset(found)


def show(marks):
    return " ".join(SHOW[m] for m in sorted(marks, key=list(SHOW).index)) or "none"


def compare_marks(ma, mb):
    """None when the marks agree; 'differ' (compare() answers DIFFERENT) when both names carry marks and neither set holds the other (Jr. / Sr.,
    II / III, Filho / Neto); 'one' when one name carries a mark the other lacks (Iztok Fister Jr. / Iztok Fister)"""
    if ma == mb:
        return None
    if ma and mb and not (ma < mb or mb < ma):
        return "differ"
    return "one"
