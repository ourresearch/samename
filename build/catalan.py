"""Build samename/data/catalan_given_names.csv: Catalan / Spanish (Castilian) forms of one given name (Jordi / Jorge,
Josep / José, Joan / Juan, Lluís / Luis, Xavier / Javier, Joaquim / Joaquín).

Why: Spanish civil registries let people in Catalonia, Valencia and the Balearic Islands register the Catalan form of
their name, and many records made before 1977 hold the Castilian form, so one researcher appears as "José Puig" on old
papers and "Josep Puig" on new ones. #2597's variant table (Wikidata + ORCID) kept Josep / José and Joan / Juan but
rejected Jordi / Jorge, because its test also asked for the two forms never to be co-authors; under #2844's scope (same
name, not same person) a pair stays a variant and the co-author rate goes into its likelihood ratio instead.

Sources:
- Idescat, "Names of the population, Catalonia 2025" (based on INE's census; names with frequency >= 4), retrieved
  3 Dec 2026 (~/ox/oxdata/same-name-master-function/sources/idescat_noms.csv). A pair is kept only when both forms are
  registered names in Catalonia for the same sex, each held by >= MIN_PEOPLE people.
- Wikidata (CC0) "said to be the same as" (P460) between given-name items, as pulled by #2597
  (~/ox/oxdata/transliteration-letter-swaps-for-name-matching/sources/wikidata_p460_given_names.csv, 27 Nov 2026).
- #2597's given_name_variants.csv (Wikidata P460 refs per pair; it holds pairs whose labels #2597's raw extract
  lacked, e.g. Jordi / Jorge Q17523812 ~ Q14346236).
- Catalan -> Castilian spelling correspondences (RULES below; Institut d'Estudis Catalans orthography vs Real Academia
  Española): a rule pair needs both outputs registered, as above.

Also: Wikidata pairs stated directly as Catalan (P407 Q7026) "said to be the same as" (P460) Spanish (P407 Q1321)
(build/wikidata_catalan_pairs.py), minus pairs Wikidata marks "different from" (P1889).

Output: samename/data/catalan_candidates.csv: a, b (lowercase, accents kept), sex, n_a, n_b (people in Catalonia),
source (rule id and every Wikidata statement, space-separated). Candidates only: build/catalan_final.py keeps the ones
judged one name and writes catalan_given_names.csv.
"""
import csv
import itertools
import os
import re
import unicodedata

SRC = os.path.expanduser("~/ox/oxdata/same-name-master-function/sources/idescat_noms.csv")
P460 = os.path.expanduser("~/ox/oxdata/transliteration-letter-swaps-for-name-matching/sources/wikidata_p460_given_names.csv")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/catalan_candidates.csv")
GNV = os.path.expanduser("~/ox/oxdata/same-name-master-function/sources/given_name_variants_2597_all.csv")   # copy of #2597's table, 3 Dec
WD_CAES = os.path.expanduser("~/ox/oxdata/same-name-master-function/sources/wikidata_catalan_castilian_pairs.csv")
MIN_PEOPLE = 100

RULES = [  # (id, Catalan pattern, Castilian replacement, example)
    ("CA01", r"^LL", "L", "Lluís / Luis, Llorenç / Lorenzo"),
    ("CA02", r"^X", "J", "Xavier / Javier"),
    ("CA03", r"Ç", "Z", "Llorenç / Lorenzo"),
    ("CA04", r"SS", "S", "Assumpta / Asunta"),
    ("CA05", r"QU(?=[EI])", "GU", "Miquel / Miguel"),
    ("CA06", r"ASI$", "ACIO", "Ignasi / Ignacio"),
    ("CA07", r"I$", "IO", "Antoni / Antonio, Sergi / Sergio"),
    ("CA08", r"Í$", "ÍN", "Martí / Martín, Agustí / Agustín"),
    ("CA09", r"IM$", "ÍN", "Joaquim / Joaquín"),
    ("CA10", r"([BDFGKLMNPRSTVZ])$", r"\1O", "Albert / Alberto, Alfons / Alfonso, Gerard / Gerardo"),
    ("CA11", r"C$", "QUE", "Enric / Enrique"),
    ("CA12", r"ESC$", "ISCO", "Francesc / Francisco"),
    ("CA13", r"CIÓ$", "CIÓN", "Concepció / Concepción"),
    ("CA14", r"Ï", "I", "Lluïsa / Luisa"),
    ("CA15", r"L·L", "L", "Marcel·lí / Marcelino"),
]


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).lower()


def load_register():
    reg = {}
    for line in open(SRC, encoding="utf-8-sig"):
        m = re.match(r"^\d+,([MW]),(.+?),([\d,]+),[\d.]+,[\d.]+$", line.strip())
        if not m:
            continue
        sex, names, n = m.group(1), m.group(2), int(m.group(3).replace(",", ""))
        for nm in names.split("/"):                    # "MARIA/MARÍA": accent spellings counted together
            key = (nm.strip(), sex)
            reg[key] = max(reg.get(key, 0), n)
    return reg


def rewrites(name, depth=3):
    """every name reachable by applying up to `depth` RULES, with the rule ids used"""
    out, frontier = {}, {name: ()}
    for _ in range(depth):
        nxt = {}
        for nm, used in frontier.items():
            for rid, pat, rep, _ in RULES:
                if rid in used:
                    continue
                new = re.sub(pat, rep, nm)
                if new != nm and new not in out:
                    out[new] = used + (rid,)
                    nxt[new] = used + (rid,)
        frontier = nxt
    return out


def main():
    reg = load_register()
    single = {k: v for k, v in reg.items() if " " not in k[0] and v >= MIN_PEOPLE}
    by_name = {}
    for (nm, sex), n in single.items():
        by_name.setdefault(nm, {})[sex] = n
    pairs = {}

    def add(a, b, sex, src):
        if fold(a) == fold(b):
            return
        key = tuple(sorted((a, b))) + (sex,)
        pairs.setdefault(key, set()).add(src)

    for (nm, sex), n in single.items():
        for new, used in rewrites(nm).items():
            if (new, sex) in single:
                add(nm, new, sex, "rule:" + "+".join(used))
    for r in csv.DictReader(open(WD_CAES, encoding="utf-8")):        # Wikidata: Catalan item P460 Spanish item
        a, b = (r["ca_label"] or "").upper(), (r["es_label"] or "").upper()
        if r["p1889"] == "true":
            continue
        for sex in "MW":
            if (a, sex) in single and (b, sex) in single:
                add(a, b, sex, f"wikidata-ca-es:{r['ca_item']}~{r['es_item']}")
    for r in csv.DictReader(open(GNV, encoding="utf-8")):            # #2597's variant table: Wikidata refs Qa~Qb
        refs = [x for x in r["refs"].split(";") if re.match(r"^Q\d+~Q\d+$", x)]
        a, b = r["name_a"].upper(), r["name_b"].upper()
        for sex in "MW":
            for ka in [k for k in single if k[1] == sex and fold(k[0]) == fold(a)]:
                for kb in [k for k in single if k[1] == sex and fold(k[0]) == fold(b)]:
                    for ref in refs[:1]:
                        add(ka[0], kb[0], sex, "wikidata:" + ref)
    for r in csv.DictReader(open(P460, encoding="utf-8")):
        a, b = (r["la"] or "").upper(), (r["lb"] or "").upper()
        for sex in "MW":
            if (a, sex) in single and (b, sex) in single:
                add(a, b, sex, "wikidata:" + r["a"].rsplit("/", 1)[-1] + "~" + r["b"].rsplit("/", 1)[-1])
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["a", "b", "sex", "n_a", "n_b", "source"])
        for (a, b, sex), src in sorted(pairs.items(), key=lambda kv: -min(single[(kv[0][0], kv[0][2])],
                                                                             single[(kv[0][1], kv[0][2])])):
            srcs = sorted(src)
            wd = [s for s in srcs if s.startswith("wikidata")]
            ru = [s for s in srcs if s.startswith("rule")]
            w.writerow([a.lower(), b.lower(), sex, single[(a, sex)], single[(b, sex)], " ".join(ru[:1] + wd)])
    print(len(pairs), "pairs ->", OUT)


if __name__ == "__main__":
    main()
