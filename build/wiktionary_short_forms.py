"""Short forms of given names from English Wiktionary (oxjob #3501).

Source: kaikki.org's wiktextract extracts of English Wiktionary, part of speech "name", one file per language
(https://kaikki.org/dictionary/<Language>/pos-name/kaikki.org-dictionary-<Language>-by-pos-name.jsonl), kept in
~/ox/oxdata/samename-short-forms/sources/kaikki/ (retrieved.txt has the date). Wiktionary text is CC BY-SA 4.0.

Rows (data/given_short_forms.tsv): short, long, rel, lang, page, ambiguous, both_genders
  rel = short_form   a given-name sense glossed "diminutive / short form / pet form / nickname / shortening /
                     hypocoristic / clipping / contraction of the ... given name(s) X, Y and Z"
        etymology    an etymology template clipping / contraction / short for / hypocoristic naming the long form
        greek_case   a Greek given name's vocative or accusative (Νίκο for Νίκος, Kosta for Kostas), romanized
  Dropped: rows whose short form is, in Wiktionary, a given name of the other gender in its own right (Andrea,
        the Greek vocative of Andreas, is a female name in English and German; Swedish Anne for Arne; George for
        Georgina).
  ambiguous = 1 when the short form is glossed as the short form of male and of female names (Chris: Christopher
        and Christina; Dan: Daniel and Danielle; Ali: Alistair and Alison). A table only joins listed pairs, so an
        ambiguous short form is still no looser than an initial (C. Smith is already COMPATIBLE with both).
  both_genders = 1 for an otherwise dropped row whose short form is a clipping (a prefix) of the long form (Chris /
        Christina; Chris is also a male name; #2844 gap 7): samename reads it only with weak_short_forms on, as TYPO.
Names in other scripts are written with the entry's own romanization (Νίκος -> nikos, Микола -> mykola).
Words are folded with swaps.fold_ext. Joined compound forms (Giambattista, contraction of Giovanni Battista) are
written with the two words glued (giovannibattista), because samename also reads two adjacent words glued.
  python build/wiktionary_short_forms.py
"""
import collections, csv, glob, json, os, re, sys, unicodedata

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from samename import swaps                      # noqa: E402

SRC = os.path.expanduser("~/ox/oxdata/samename-short-forms/sources/kaikki")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/given_short_forms.tsv")
LATIN = re.compile(r"^[A-Za-zÀ-ɏḀ-ỿ'’ -]+$")
REL = re.compile(r"\b(?:diminutive|short form|shortened form|shortening|pet form|nickname|hypocoristic|clipping|"
                 r"contraction|short)\b[^.;:]*? of (?:the |a |an )?(?:[A-Za-z]+ ){0,3}?(?:given )?names? "
                 r"(?:such as )?([^.;:]+)", re.I)
OWN = re.compile(r"^(?:A|An)? ?(?:[a-z]+ )?(?:male|female|unisex) given name\b(?!,? (?:and )?(?:a )?(?:common )?"
                 r"(?:diminutive|short|pet|nickname))", re.I)
GENDER = re.compile(r"\b(male|female|unisex)\b")
ETY = {"clipping", "clip", "contraction", "short for", "hypocoristic", "abbreviation", "abbrev"}


def deaccent(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def roman(entry):
    for f in entry.get("forms", []):
        if "romanization" in f.get("tags", []):
            return f["form"]
    return None


def key(word):
    """folded form of a (possibly multi-word) name; None when not Latin after romanization"""
    if not word or not LATIN.match(word):
        return None
    parts = [swaps.fold_ext(p) for p in re.split(r"[ -]+", word.replace("’", "").replace("'", "")) if p]
    return "".join(parts) if parts else None


def targets(text):
    text = re.sub(r"\([^)]*\)", "", text)
    text = re.sub(r"\b(?:or|and) (?:of )?(?:its|their) (?:variants?|cognates?|forms?)\b.*", "", text)
    text = re.sub(r"\b(?:etc|from \w+|in \w+|equivalent to .*|roughly .*|of \w+ usage)\b.*", "", text)
    out = []
    for t in re.split(r",\s*|\s+(?:and|or|and/or)\s+|/", text):
        t = t.strip(" .")
        if t and t[0].isupper() and len(t.split()) <= 3:
            out.append(t)
    return out


def main():
    entries = []
    romans = collections.defaultdict(dict)       # lang -> native word -> romanization
    for fn in sorted(glob.glob(f"{SRC}/*.jsonl")):
        for line in open(fn, encoding="utf-8"):
            d = json.loads(line)
            if not any("given name" in g for s in d.get("senses", []) for g in s.get("glosses", [])):
                continue
            entries.append(d)
            r = roman(d)
            if r:
                romans[d["lang"]][deaccent(d["word"])] = r
                romans[d["lang"]][d["word"]] = r

    def latin_of(word, lang):
        if LATIN.match(word):
            return word
        return romans[lang].get(word) or romans[lang].get(deaccent(word))

    rows = {}
    multi = []
    own_sense = collections.defaultdict(set)      # (lang, short key) -> {'own'} / genders of short-form senses
    gender_of = collections.defaultdict(set)

    row_gender = {}

    def add(short, long_, rel, lang, page, gender=None):
        ks, kl = key(short), key(long_)
        if not ks or not kl or ks == kl or len(ks) < 2:
            return
        rows.setdefault((ks, kl), (rel, lang, page))
        if gender:
            row_gender.setdefault((ks, kl), gender)
        if " " in long_.strip():
            multi.append((short, long_.strip(), rel, lang, page))

    for d in entries:
        lang, page = d["lang"], d["word"]
        w = latin_of(page, lang)
        if not w:
            continue
        for s in d.get("senses", []):
            for g in s.get("glosses", []):
                if "given name" not in g:
                    continue
                m = REL.search(g)
                if m:
                    gm = GENDER.search(g[:m.end(0)])
                    for t in targets(m.group(1)):
                        lt = latin_of(t, lang)
                        if lt:
                            add(w, lt, "short_form", lang, page, gm.group(1) if gm else None)
                            if gm:
                                gender_of[key(w)].add(gm.group(1))
                elif OWN.search(g):
                    og = GENDER.search(g)
                    own_sense[key(w)].add(og.group(1) if og else "unisex")
        for t in d.get("etymology_templates", []):
            if t["name"] in ETY and t["args"].get("1") == d.get("lang_code"):
                tgt = t["args"].get("2") or ""
                lt = latin_of(tgt, lang)
                if lt and tgt:
                    add(w, lt, "etymology", lang, page)
        if lang == "Greek" and "given name" in json.dumps(d.get("senses", [])):
            gg = GENDER.search(json.dumps(d.get("senses", [])))
            nom = None
            for f in d.get("forms", []):
                tags = set(f.get("tags", []))
                if {"nominative", "singular"} <= tags and f.get("roman"):
                    nom = f["roman"]
            for f in d.get("forms", []):
                tags = set(f.get("tags", []))
                if nom and f.get("roman") and "singular" in tags and tags & {"vocative", "accusative"}:
                    add(f["roman"], nom, "greek_case", lang, page, gg.group(1) if gg else None)

    # a short form that is also a given name of the other gender in its own right is two names, not one:
    # Andrea (Greek vocative of Andreas; a female name in English, German, Italian), Anne (Swedish for Arne), George
    # Exception (oxjob #2844 / #3490 gap 7, 16 Dec 2026): a clipped short form (a prefix of the long form, rel
    # short_form, glossed as a short form of the long name) is kept, marked both_genders = 1, even when it is also an
    # own name of the other gender: Chris is a male given name and a diminutive of Christina. samename reads these rows
    # as weaker (TYPO), and only with its weak_short_forms switch on. Andrea / Andreas (greek_case) stays dropped.
    dropped, both = [], set()
    for (ks, kl) in list(rows):
        g = row_gender.get((ks, kl))
        other = {"male": "female", "female": "male"}.get(g)
        if other and other in own_sense.get(ks, ()):
            if rows[(ks, kl)][0] == "short_form" and kl.startswith(ks):
                both.add((ks, kl))
                continue
            dropped.append((ks, kl))
            del rows[(ks, kl)]
    print("dropped (short form is an own name of the other gender):", len(dropped), dropped[:15])
    print("kept as both_genders (clipped short forms):", len(both), sorted(both))
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["short", "long", "rel", "lang", "page", "ambiguous", "both_genders"])
        for (ks, kl), (rel, lang, page) in sorted(rows.items()):
            amb = int(len(gender_of.get(ks, set()) - {"unisex"}) > 1)
            w.writerow([ks, kl, rel, lang, page, amb, int((ks, kl) in both)])
    print(len(rows), "pairs;", collections.Counter(v[0] for v in rows.values()))


if __name__ == "__main__":
    main()
