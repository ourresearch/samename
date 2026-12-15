"""Build data/greek_romanizations.tsv: every Latin spelling of a Greek given name that the published romanization
systems give (oxjob #3500).

Systems (English Wikipedia, "Romanization of Greek", revision 1360821942, 23 Jun 2026, CC BY-SA 4.0; table "Modern
Greek"): BGN/PCGN 1962, ELOT 743 type 2 (transcription; Greek and Cypriot passports), UN 1987, ISO 843:1997, ELOT 743
type 1, ALA-LC 2010; plus the same page's "Ancient Greek" table for the traditional Latinized spellings (b, c, ph, ch,
y, u for ou). Diacritics are folded (ī -> i, ē -> e, ō -> o, v̱ -> v), as journals print them.
Names: Wikidata given-name items with a Greek-script native label (P1705, writing system P282 = Greek alphabet) or a
Greek label (CC0), queried 15 Dec 2026 (~/ox/oxdata/samename-given-name-spelling-variants/sources/).
Each Greek segment may take any of its systems' spellings independently (people mix systems: Emmanouel = ELOT except
ALA-LC eta). Rows: latin <TAB> greek name. Usage: python build/greek_romanization.py <wikidata tsv> ... > out.tsv"""
import itertools, re, sys, unicodedata

# segment -> spellings, from the Modern Greek table (all six columns), + the Ancient table where marked (anc)
SEG = {
    "αι": ["e", "ai", "ae"],                         # BGN e; others ai; anc ae
    "αυ": ["av", "af", "au"], "ευ": ["ev", "ef", "eu"], "ηυ": ["iv", "if", "iu", "eu"],
    "ει": ["i", "ei"], "οι": ["i", "oi", "oe"], "ου": ["ou", "u"], "υι": ["i", "yi", "ui"], "ωυ": ["oy", "ou"],
    "γγ": ["ng", "gg"], "γκ": ["g", "gk", "ng"], "γξ": ["nx", "gx"], "γχ": ["nkh", "nch", "gch"],
    "μπ": ["b", "mp", "mb"], "ντ": ["d", "nt", "nd"],
    "α": ["a"], "β": ["v", "b"], "γ": ["g", "y", "gh"], "δ": ["d", "dh"], "ε": ["e"], "ζ": ["z"],
    "η": ["i", "e"], "θ": ["th"], "ι": ["i"], "κ": ["k", "c"], "λ": ["l"], "μ": ["m"], "ν": ["n"], "ξ": ["x", "ks"],
    "ο": ["o"], "π": ["p"], "ρ": ["r"], "σ": ["s"], "ς": ["s"], "τ": ["t"], "υ": ["y", "i", "u"], "φ": ["f", "ph"],
    "χ": ["ch", "kh", "h"], "ψ": ["ps"], "ω": ["o"],
}
MAX_FORMS = 4096


def strip(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn" or c == "̈")   # keep diaeresis: ϊ splits αι


def segments(g):
    g = strip(g)
    out, i = [], 0
    while i < len(g):
        if g[i] == "̈":
            i += 1; continue
        two = g[i:i + 2]
        if len(two) == 2 and two in SEG and not (i + 2 < len(g) and g[i + 2] == "̈"):
            out.append(two); i += 2
        elif g[i] in SEG:
            out.append(g[i]); i += 1
        else:
            return None
    return out


def forms(g):
    seg = segments(g)
    if not seg:
        return set()
    opts = [SEG[s] for s in seg]
    n = 1
    for o in opts:
        n *= len(o)
    if n > MAX_FORMS:
        return set()
    return {"".join(p) for p in itertools.product(*opts)}


if __name__ == "__main__":
    names = set()
    for fn in sys.argv[1:]:
        for line in open(fn, encoding="utf-8"):
            for m in re.finditer(r'"([^"]+)"@(el|mul|grc)', line):
                if re.fullmatch(r"[Ͱ-Ͽἀ-῿]+", m.group(1)):
                    names.add(m.group(1))
    print("latin\tgreek")
    for g in sorted(names):
        for f in sorted(forms(g)):
            print(f"{f}\t{strip(g).replace(chr(0x308), '')}")
    print(len(names), "Greek names", file=sys.stderr)
