"""Institution tables for compare_aff (oxjob #3107).

  aff_ror_names.tsv.gz    every name ROR gives an organisation (display name, labels in other languages, aliases,
                          acronyms), folded, with the ROR id: tells a campus or city that is part of an organisation's
                          name ("University of California, Los Angeles") from an address, and later bridges
                          translations (Universität Wien = University of Vienna).
  aff_ror_rel.tsv.gz      ROR relationships (parent / child / related / successor / predecessor) between active
                          organisations: a member institution and its system ('University of Science, VNU-HCM' /
                          'Vietnam National University Ho Chi Minh City'), which OpenAlex lineage often lacks.
  aff_institutions.tsv.gz OpenAlex institutions (the ids the affiliation matcher returns): ROR id, country, city, type,
                          and lineage (ancestor ids), for the institution-level answers (same institution, nested,
                          related).
Sources: ROR data (CC0) as copied into `openalex.institutions.ror`; OpenAlex institutions (CC0)
`openalex.institutions.institutions` + `institution_ancestors`. Read on desk via ~/ox/scripts/dbx.py (~$0.10).
  python3 build/aff_ror.py            (all three; --rel-only: aff_ror_rel.tsv.gz alone)
"""
import csv, gzip, os, re, sys

sys.path.insert(0, os.path.expanduser("~/ox/scripts"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from samename.text import fold  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data")
NAMES = """
SELECT REPLACE(id, 'https://ror.org/', '') AS ror, n.value AS name, n.lang AS lang, ARRAY_JOIN(n.types, ' ') AS types
FROM openalex.institutions.ror LATERAL VIEW EXPLODE(names) x AS n WHERE status = 'active'"""
REL = """
SELECT REPLACE(id, 'https://ror.org/', '') AS ror, LOWER(r.type) AS type, REPLACE(r.id, 'https://ror.org/', '') AS other
FROM openalex.institutions.ror LATERAL VIEW EXPLODE(relationships) x AS r WHERE status = 'active'"""
INST = """
SELECT i.id, REPLACE(i.ror_id, 'https://ror.org/', '') AS ror, i.display_name, i.country, i.city, i.type,
       ARRAY_JOIN(FILTER(a.lineage_ids, x -> x <> i.id), ' ') AS ancestors
FROM openalex.institutions.institutions i LEFT JOIN openalex.institutions.institution_ancestors a ON a.institution_id = i.id
WHERE i.merge_into_id IS NULL"""


def key(s):
    return re.sub(r"[^a-z0-9]+", " ", fold(s)).strip()


def main():
    from dbx import sql
    rel = sql(REL, expect_min=1)
    with gzip.open(f"{DATA}/aff_ror_rel.tsv.gz", "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["ror", "type", "other"])
        for r in sorted(rel, key=lambda r: (r["ror"], r["type"], r["other"])):
            w.writerow([r["ror"], r["type"], r["other"]])
    print(len(rel), "relationships")
    if "--rel-only" in sys.argv:
        return
    names = sql(NAMES, expect_min=1)
    with gzip.open(f"{DATA}/aff_ror_names.tsv.gz", "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["key", "ror", "types", "lang", "name"])
        for r in sorted(names, key=lambda r: (key(r["name"]), r["ror"])):
            if key(r["name"]):
                w.writerow([key(r["name"]), r["ror"], r["types"], r["lang"] or "", r["name"].replace("\t", " ")])
    inst = sql(INST, expect_min=1)
    with gzip.open(f"{DATA}/aff_institutions.tsv.gz", "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["id", "ror", "display_name", "country", "city", "type", "ancestors"])
        for r in sorted(inst, key=lambda r: int(r["id"])):
            w.writerow([f"I{r['id']}", r["ror"] or "", (r["display_name"] or "").replace("\t", " "), r["country"] or "",
                        (r["city"] or "").replace("\t", " "), r["type"] or "",
                        " ".join(f"I{x}" for x in (r["ancestors"] or "").split())])
    print(len(names), "names,", len(inst), "institutions")


if __name__ == "__main__":
    main()
