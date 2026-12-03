"""Build samename/data/korean_spellings.tsv: Latin spellings of every Hangul syllable and every Hanja (Korean reading of a
Han character), for Korean names written in Hangul (김광훈) or in Hanja (金光勳) vs Latin bylines (Kwanghoon Kim).

Sources:
- Hanja -> Hangul readings: Unicode Unihan kHangul (Unicode License), every listed reading, including both forms of the
  initial-sound rule (李 = 리 / 이, 柳 = 류 / 유, 林 = 림 / 임, 羅 = 라 / 나, 盧 = 로 / 노).
- Hangul syllable -> Latin: the syllable's jamo (Unicode's algorithmic decomposition) spelled in Revised Romanization
  (2000), McCune-Reischauer without diacritics (ŏ -> o, ŭ -> u), and the common name spellings of each jamo (ㅓ as u:
  Jung / Sung / Jun; ㅜ as oo: Hoon / Soo; ㅣ as ee: Hee; ㅡ as u: Kum). Written as alternatives.
- Conventional surname spellings (Lee, Rhee, Yi for 이; Park, Pak for 박; Choi for 최; Sohn for 손 ...): SURNAMES below,
  the spellings in common use listed by the National Institute of Korean Language's surname romanization survey and
  Wikipedia's "List of Korean surnames". Applied to the syllable whether it is the surname or not; the matcher decides.
Output columns: char, spellings (space-separated).
"""
import collections
import os
import re

SRC = os.path.expanduser("~/ox/oxdata/same-name-master-function/sources/unihan/Unihan_Readings.txt")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/korean_spellings.tsv")

INITIAL = [["g", "k"], ["kk", "gg", "k"], ["n"], ["d", "t"], ["tt", "dd"], ["r", "l"], ["m"], ["b", "p"], ["pp", "bb"],
           ["s", "sh"], ["ss", "s"], [""], ["j", "ch"], ["jj", "tch"], ["ch"], ["k"], ["t"], ["p"], ["h"]]
MEDIAL = [["a"], ["ae", "ai"], ["ya"], ["yae"], ["eo", "o", "u"], ["e"], ["yeo", "yo", "yu", "you"], ["ye"], ["o", "oh"],
          ["wa"], ["wae"], ["oe", "oi", "wae"], ["yo", "you"], ["u", "oo"], ["wo", "weo"], ["we"], ["wi", "wee"],
          ["yu", "yoo", "you"], ["eu", "u"], ["ui", "eui", "ee", "i"], ["i", "ee"]]
FINAL = [[""], ["k", "g"], ["k"], ["k"], ["n"], ["n"], ["n"], ["t", "d"], ["l", "r"], ["k", "l"], ["m"], ["l"], ["l"],
         ["l"], ["p"], ["l"], ["m"], ["p", "b"], ["p"], ["t", "s"], ["t", "ss"], ["ng"], ["t", "j"], ["t"], ["k"], ["t"],
         ["p"], ["t", "h"]]
SURNAMES = {
    "이": "lee yi rhee ri i", "리": "lee ri rhee", "박": "park pak bak", "최": "choi choe choy", "김": "kim gim",
    "정": "jung jeong chung cheong", "강": "kang gang", "조": "cho jo", "윤": "yoon yun", "장": "jang chang",
    "임": "lim im yim", "림": "lim rim", "한": "han", "오": "oh o", "서": "seo suh so", "신": "shin sin",
    "권": "kwon gwon", "황": "hwang", "안": "ahn an", "송": "song", "전": "jeon jun chun chon", "홍": "hong",
    "고": "ko go koh", "문": "moon mun", "양": "yang", "손": "son sohn", "배": "bae pae", "백": "baek paek paik back",
    "허": "heo hur huh", "유": "yoo yu you", "류": "ryu yoo yu rhyu", "남": "nam", "심": "shim sim", "노": "noh no",
    "로": "roh ro", "하": "ha", "곽": "kwak gwak", "성": "sung seong", "차": "cha", "주": "joo ju chu",
    "우": "woo wu u", "구": "koo gu ku", "민": "min", "나": "na", "라": "ra", "진": "jin chin", "지": "ji chi",
    "엄": "eom um uhm", "채": "chae", "원": "won", "천": "chun cheon", "방": "bang pang", "공": "kong gong",
    "현": "hyun hyeon", "함": "ham", "변": "byun byeon pyun", "염": "yeom yum", "여": "yeo yuh", "추": "choo chu",
    "도": "do doh", "석": "seok suk", "선": "sun seon", "설": "seol sul", "길": "gil kil", "연": "yeon yun",
    "위": "wi wee", "표": "pyo", "명": "myung myeong", "기": "ki gi", "반": "ban pan", "금": "keum kum geum",
    "육": "yook yuk", "국": "kook guk", "은": "eun", "편": "pyeon pyun", "경": "kyung gyeong", "봉": "bong",
    "부": "boo bu", "용": "yong", "예": "ye", "탁": "tak",
}


def syllable_spellings(syl):
    code = ord(syl) - 0xAC00
    if not 0 <= code < 11172:
        return set()
    ini, med, fin = code // 588, (code % 588) // 28, code % 28
    out = set()
    for i in INITIAL[ini]:
        for m in MEDIAL[med]:
            for f in FINAL[fin]:
                if i == "" and m in ("u", "oo") and not f:
                    out |= {"u", "oo", "woo", "wu"}          # 우 Woo
                    continue
                if m in ("u", "oo") and f == "n":
                    out.add(i + "une")                       # 준 June, 순 Soon / Sune
                if i == "s" and m.startswith(("i", "ee", "y", "wi")):
                    out.add("sh" + m + f)                    # 시 Shi, 신 Shin
                out.add(i + m + f)
    return out | set(SURNAMES.get(syl, "").split())


def main():
    table = collections.defaultdict(set)
    for code in range(11172):
        s = chr(0xAC00 + code)
        table[s] = syllable_spellings(s)
    n_hanja = 0
    hanja = collections.defaultdict(str)
    for line in open(SRC, encoding="utf-8"):
        if "\tkHangul\t" not in line:
            continue
        cp, _, vals = line.rstrip("\n").split("\t")
        ch = chr(int(cp[2:], 16))
        for v in vals.split():
            syl = v.split(":")[0]
            if len(syl) == 1:
                table[ch] |= syllable_spellings(syl)
                hanja[ch] += syl
        n_hanja += 1
    with open(OUT, "w", encoding="utf-8") as f:
        for ch in sorted(table):
            if table[ch]:
                f.write(ch + "\t" + " ".join(sorted(table[ch])) + "\n")
    with open(OUT.replace("korean_spellings.tsv", "korean_hanja.tsv"), "w", encoding="utf-8") as f:
        for ch in sorted(hanja):
            f.write(ch + "\t" + hanja[ch] + "\n")
    print(len(table), "characters (11,172 Hangul syllables +", n_hanja, "Hanja) ->", OUT)


if __name__ == "__main__":
    main()
