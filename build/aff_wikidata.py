"""Ownership ties between organisations, from Wikidata, for compare_aff (oxjob #3107).

  aff_wd_ties.tsv.gz   child ROR id, parent ROR id, kind, Wikidata property. kind 'owned': the child is part of,
                       owned by or a subsidiary of the parent (P749 parent organization, P361 part of, P127 owned by;
                       and the reverse statements P355 subsidiary, P527 has part, P1830 owner of). kind 'affiliated':
                       P1416 affiliation, a looser tie (a teaching hospital's university), kept apart so it can be
                       measured on its own.

ROR says a hospital is 'related' to a university whether the university owns it or not; Wikidata often says which.
Only statements whose both ends carry a ROR id (P6782) are kept.
Source: Wikidata (CC0), the public SPARQL endpoint https://query.wikidata.org/sparql (free; ~1 min in all).
  python3 build/aff_wikidata.py
"""
import csv, gzip, io, os, time, urllib.parse, urllib.request

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data")
UP = {"P749": "owned", "P361": "owned", "P127": "owned", "P1416": "affiliated"}   # subject is the child
DOWN = {"P355": "owned", "P527": "owned", "P1830": "owned"}                        # subject is the parent
Q = "SELECT ?ra ?rb WHERE { ?a wdt:P6782 ?ra . ?a wdt:%s ?b . ?b wdt:P6782 ?rb . }"


def fetch(prop):
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": Q % prop})
    req = urllib.request.Request(url, headers={"Accept": "text/csv", "User-Agent": "samename-aff-ties/0.1 (https://openalex.org)"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return list(csv.DictReader(io.StringIO(r.read().decode("utf-8"))))
        except Exception:   # noqa: BLE001  (the endpoint times out now and then)
            if attempt == 3:
                raise
            time.sleep(10 * (attempt + 1))


def main():
    rows = set()
    for prop, kind in list(UP.items()) + list(DOWN.items()):
        got = fetch(prop)
        for r in got:
            a, b = r["ra"].strip(), r["rb"].strip()
            if a and b and a != b:
                rows.add((a, b, kind, prop) if prop in UP else (b, a, kind, prop))
        print(prop, len(got), flush=True)
        time.sleep(2)
    with gzip.open(f"{DATA}/aff_wd_ties.tsv.gz", "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["child", "parent", "kind", "prop"])
        for r in sorted(rows):
            w.writerow(r)
    print(len(rows), "ties ->", f"{DATA}/aff_wd_ties.tsv.gz")


if __name__ == "__main__":
    main()
