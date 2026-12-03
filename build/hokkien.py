"""Build samename/data/han_hokkien.csv: Han characters' Hokkien readings in the Latin spellings Singapore, Malaysia,
the Philippines and Indonesia use in names (陳 = Tan, 林 = Lim, 黃 = Ng / Wee / Ooi, 蔡 = Chua, 福 = Hock).

Why: Hokkien-speaking researchers print dialect spellings ("Tan Kah Kee" for 陳嘉庚, pinyin Chen Jiageng), so neither
pinyin nor the Cantonese table links their Han name to their byline.

Sources:
- Character readings in Pe̍h-ōe-jī (POJ, the church romanization of Hokkien), from the ChhoeTaigi database
  (github.com/ChhoeTaigi/ChhoeTaigiDatabase, retrieved 3 Dec 2026): iTaigi Chinese-Taiwanese dictionary (CC0) and the
  2002+ Taiwan-Chinese online dictionary (CC BY-SA 4.0). A character's reading is taken from single-character entries
  and from words whose Han spelling has as many characters as the POJ has syllables (aligned one to one); each
  reading keeps its count of supporting entries.
- POJ -> name spellings: conventions of Singapore / Malaysia / Philippine registration (Wikipedia, "Chinese language
  romanisation in Singapore"; "List of common Chinese surnames", Min Nan column): tones and nasal marks dropped, chh
  -> ch, o͘ -> o / oh / oo, oa -> ua / wa, ui -> wee / ooi, final k after a short vowel -> ck (Hock, Teck), zero
  initial i -> y. Written as alternatives; build/attest.py keeps only those OpenAlex bylines attest.
Penang / Teochew-influenced spellings seen on ORCID records of Malaysian researchers (#2844 EXPLORE § 8): o͘ -> or
(許 Khor), e -> ay / ee (鄭 Tay / Tee).
Taiwanese dictionaries are mostly colloquial readings; names often use literary ones. Both are kept (counts tell).

Output columns: char, poj (toneless POJ, o͘ written oo), n (supporting entries), spellings (space-separated).
"""
import collections
import csv
import os
import re

SRC = os.path.expanduser("~/ox/oxdata/same-name-master-function/sources")
FILES = ["ChhoeTaigi_iTaigiHoataiTuichiautian.csv", "ChhoeTaigi_TaihoaSoanntengTuichiautian.csv"]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/han_hokkien.csv")
HAN = re.compile(r"^[㐀-鿿\U00020000-\U0003134f]+$")

INITIALS = ["chh", "ch", "ph", "th", "kh", "ng", "p", "b", "m", "t", "n", "l", "k", "g", "h", "s", "j"]
INITIAL = {"chh": ["ch", "chh", "c"], "ch": ["ch", "c"], "ph": ["ph", "p"], "th": ["th", "t"], "kh": ["kh", "k"],
           "j": ["j", "z"]}
FINAL = [  # (POJ final pattern, spellings); first match wins, so longer patterns first
    ("oai", ["uai", "wai"]), ("oan", ["uan", "wan", "oan"]), ("oat", ["uat", "wat", "oat"]), ("oang", ["uang"]),
    ("oeh", ["ueh", "weh", "oeh"]), ("oe", ["ue", "we", "oe", "oei"]), ("oa", ["ua", "wa", "oa"]),
    ("oo", ["o", "oh", "oo", "ou", "or"]), ("iong", ["iong", "eong", "ong"]), ("iok", ["iok", "ok"]),
    ("ian", ["ian", "ien", "ean"]), ("iat", ["iat", "iet"]), ("iau", ["iau", "iao"]), ("iu", ["iu", "eo", "eoh", "ew"]),
    ("io", ["io", "eo", "eoh"]), ("ui", ["ui", "wee", "ooi", "wi"]), ("un", ["un", "oon"]),
    ("eng", ["eng", "ing"]), ("ek", ["ek", "eck", "ik"]), ("ok", ["ok", "ock"]), ("ak", ["ak", "ack"]),
    ("i", ["i", "ee"]), ("u", ["u", "oo"]), ("e", ["e", "eh", "ay", "ee"]), ("o", ["o", "oh", "or"]),
]


def toneless(poj_input):
    """POJ input form ('chhui3', 'phoo', 'iunn5') -> toneless lowercase syllable with nasal 'nn' dropped"""
    s = re.sub(r"\d", "", poj_input.lower())
    return re.sub(r"nn$", "", s)


def spellings(syl):
    ini = next((i for i in INITIALS if syl.startswith(i) and len(syl) > len(i)), "")
    if syl in ("m", "ng", "hng"):                     # syllabic nasals: 黃 N̂g = Ng, 黃 Hn̂g
        return ["ng"] if syl != "m" else ["m"]
    fin = syl[len(ini):]
    fins = None
    for pat, sp in FINAL:
        if fin == pat:
            fins = list(sp)
            break
    if fins is None:
        fins = [fin]
        if fin.endswith("h") and len(fin) > 1:        # glottal stop: kept or dropped (Toh, To)
            fins.append(fin[:-1])
        elif fin[-1:] in "aeiou":
            fins.append(fin + "h")                    # Teh, Goh, Ko / Koh
    out = []
    for f in fins:
        for i in INITIAL.get(ini, [ini]):
            if ini == "" and f.startswith("i") and len(f) > 1:   # Iông = Yong
                cands = ["y" + f[1:], "y" + f, f]
            elif ini == "" and fin.startswith("i") and f.startswith("e"):   # Iûⁿ = Yeo / Yeoh
                cands = ["y" + f]
            elif ini == "" and f.startswith("u") and len(f) > 1:
                cands = ["w" + f[1:], f]
            else:
                cands = [i + f]
            for c in cands:
                if c and c not in out:
                    out.append(c)
    return out


def main():
    counts = collections.defaultdict(collections.Counter)
    for fn in FILES:
        for r in csv.DictReader(open(f"{SRC}/{fn}", encoding="utf-8-sig")):
            han = r["HanLoTaibunPoj"].strip()
            if not HAN.match(han):
                continue
            syls = [s for s in re.split(r"[-\s]+", r["PojInput"].strip()) if s]
            if len(syls) != len(han):
                continue
            for ch, s in zip(han, syls):
                t = toneless(s)
                if t.isalpha():
                    counts[ch][t] += 1
    # simplified characters (吴 许 荣) take the readings of their traditional forms (吳 許 榮): the dictionaries are
    # Taiwanese and write traditional characters (Unihan_Variants.txt, kTraditionalVariant)
    var = os.path.expanduser("~/ox/oxdata/same-name-master-function/sources/unihan/Unihan_Variants.txt")
    added = 0
    for line in open(var, encoding="utf-8"):
        if "\tkTraditionalVariant\t" not in line:
            continue
        cp, _, vals = line.rstrip("\n").split("\t")
        ch = chr(int(cp[2:], 16))
        for v in vals.split():
            tr = chr(int(v[2:].split("<")[0], 16))
            if tr != ch and tr in counts:
                for syl, n in counts[tr].items():
                    if counts[ch][syl] == 0:
                        added += 1
                    counts[ch][syl] += n
    print(added, "readings copied from traditional to simplified characters")
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["char", "poj", "n", "spellings"])
        for ch in sorted(counts):
            for syl, n in counts[ch].most_common():
                w.writerow([ch, syl, n, " ".join(spellings(syl))])
    print(len(counts), "characters,", sum(len(c) for c in counts.values()), "readings ->", OUT)


if __name__ == "__main__":
    main()
