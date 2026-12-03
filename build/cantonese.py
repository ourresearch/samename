"""Build samename/data/han_cantonese.csv: every Han character's Cantonese readings in Hong Kong-style Latin spellings.

Why: Hong Kong and Macau researchers print their names in Cantonese spellings (陳大文 = "Chan Tai Man", 張 = Cheung,
黃 = Wong), not in pinyin (Chen Dawen, Zhang, Huang). Matching "陳大文" to "Tai-Man Chan" needs the character's
Cantonese reading and how Hong Kong writes it.

Sources:
- Unicode Unihan database (Unihan_Readings.txt, kCantonese field: Jyutping readings, Unicode License v3),
  ~/ox/oxdata/same-name-master-function/sources/unihan/. Retrieved 3 Dec 2026.
- Spelling rules from Jyutping to Hong Kong government-style spellings: the Hong Kong government never published its
  method (Wikipedia, "Hong Kong Government Cantonese Romanisation"); the rules below are the conventions seen on
  Hong Kong identity-card names, written as alternatives (z -> ch / ts / tz, oeng -> eung, eoi -> ui, ...). Each
  alternative is kept only if OpenAlex bylines attest it (build/attest.py, measured on the #2844 X pair set).

Macau uses the same readings with Portuguese-influenced spellings (張 Cheong, 梁 Leong, 劉 Lao, 楊 Ieong, 許 Hoi,
余 U, 鄭 Cheang, 馮 Fong); MACAU below adds them as alternatives (Macau's identity-card spellings, as in the Macau
faculty lists of #2579).

Output columns: char, jyutping (toneless), spellings (space-separated, rule order = most usual first).
"""
import collections
import csv
import os
import re

SRC = os.path.expanduser("~/ox/oxdata/same-name-master-function/sources/unihan/Unihan_Readings.txt")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/han_cantonese.csv")

INITIALS = ["gw", "kw", "ng", "b", "p", "m", "f", "d", "t", "n", "l", "g", "k", "h", "w", "z", "c", "s", "j"]
INITIAL = {"b": ["p"], "p": ["p"], "m": ["m"], "f": ["f"], "d": ["t"], "t": ["t"], "n": ["n"], "l": ["l"],
           "g": ["k"], "k": ["k"], "ng": ["ng"], "h": ["h"], "gw": ["kw"], "kw": ["kw"], "w": ["w"],
           "z": ["ch", "ts", "tz"], "c": ["ch", "ts", "tz"], "s": ["s", "sh"], "j": ["y"], "": [""]}
FINAL = {
    "aa": ["a", "ah"], "aai": ["ai"], "aau": ["au", "ow"], "aam": ["am"], "aan": ["an"], "aang": ["ang"],
    "aap": ["ap"], "aat": ["at"], "aak": ["ak"],
    "ai": ["ai"], "au": ["au", "ow"], "am": ["am", "um"], "an": ["an", "un"], "ang": ["ang"], "ap": ["ap"],
    "at": ["at"], "ak": ["ak"],
    "e": ["e", "eh"], "ei": ["ei", "ee", "i"], "eu": ["eu"], "em": ["em"], "eng": ["eng"], "ep": ["ep"], "ek": ["ek"],
    "eoi": ["ui", "eui"], "eon": ["un", "eun"], "eot": ["ut", "eut"],
    "oe": ["oe", "euk"], "oeng": ["eung"], "oek": ["euk", "eok"],
    "i": ["i", "ee"], "iu": ["iu"], "im": ["im"], "in": ["in"], "ing": ["ing"], "ip": ["ip"], "it": ["it"],
    "ik": ["ik"],
    "o": ["o", "oh", "aw"], "oi": ["oi", "oy"], "on": ["on"], "ong": ["ong"], "ot": ["ot"], "ok": ["ok"],
    "ou": ["o", "ou", "oh"],
    "u": ["u", "oo"], "ui": ["ui", "ooi"], "un": ["un", "oon"], "ung": ["ung"], "ut": ["ut"], "uk": ["uk"],
    "yu": ["u", "ue", "yu", "yue"], "yun": ["un", "uen", "yun", "yuen"], "yut": ["ut", "uet", "yut"],
    "m": ["m"], "ng": ["ng"],
}
# z / c / s + i: Hong Kong writes the apical vowel as "ze" / "z" (施 Sze, 子 Tsz, 慈 Tsze, 芝 Chi)
SIBILANT_I = {"z": ["chi", "tsz", "tsze", "chee", "tze"], "c": ["chi", "tsz", "tsze", "chee", "tze"],
              "s": ["si", "sze", "sz", "see", "shi"]}


MACAU = {"oeng": ["eong"], "au": ["ao"], "aau": ["ao"], "eoi": ["oi"], "eng": ["eang"], "ung": ["ong"],
         "yu": ["iu"], "ik": ["ek"], "ing": ["eng"], "ei": ["ei"]}
MACAU_J = "i"          # j- written i before a vowel: 楊 Ieong, 姚 Iu


def split(syl):
    """toneless Jyutping syllable -> (initial, final), or None if it doesn't parse"""
    if syl in ("m", "ng"):
        return "", syl
    for ini in INITIALS:
        if syl.startswith(ini) and syl[len(ini):] in FINAL:
            return ini, syl[len(ini):]
    return ("", syl) if syl in FINAL else None


def spellings(syl):
    """toneless Jyutping syllable -> Hong Kong-style spellings, most usual first"""
    p = split(syl)
    if p is None:
        return []
    ini, fin = p
    if fin == "i" and ini in SIBILANT_I:
        return SIBILANT_I[ini]
    out = []
    for f in FINAL[fin] + MACAU.get(fin, []):
        for i in INITIAL[ini] + ([MACAU_J] if ini == "j" and not f.startswith(("y", "i")) else []):
            if ini == "j" and f[:1] in ("y", "i"):       # 余 jyu = Yu / Yue, 葉 jip = Yip / Ip
                cands = ([f] if f.startswith("y") else ["y" + f, f])
            else:
                cands = [i + f]
            for c in cands:
                if c and c not in out:
                    out.append(c)
    return out


def main():
    readings = collections.defaultdict(list)
    for line in open(SRC, encoding="utf-8"):
        if "\tkCantonese\t" not in line:
            continue
        cp, _, vals = line.rstrip("\n").split("\t")
        ch = chr(int(cp[2:], 16))
        for v in vals.split():
            syl = re.sub(r"\d", "", v)
            if syl not in readings[ch]:
                readings[ch].append(syl)
    bad = collections.Counter()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["char", "jyutping", "spellings"])
        for ch in sorted(readings):
            for syl in readings[ch]:
                sp = spellings(syl)
                if not sp:
                    bad[syl] += 1
                    continue
                w.writerow([ch, syl, " ".join(sp)])
    print(len(readings), "characters ->", OUT, "| unparsed syllables:", bad.most_common(10))


if __name__ == "__main__":
    main()
