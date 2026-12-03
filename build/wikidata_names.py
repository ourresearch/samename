"""Fetch Wikidata facts for the given names in samename/data/catalan_candidates.csv (oxjob #2844).

For every name (as printed, accents kept, capitalised), the given-name items (instances of given name Q202444, male Q12308941, female Q11879590 or unisex Q3409032 given name)
whose label in mul / ca / es / en is that name, with: language of work or name (P407), "said to be the same as"
(P460) neighbours, "different from" (P1889) neighbours. Source: Wikidata (CC0 1.0), query.wikidata.org, retrieved on
the run date. Output: ~/ox/oxdata/same-name-master-function/sources/wikidata_name_items.csv
(name, item, langs, p460, p1889; lists space-separated Q-ids).
"""
import csv, os, time, urllib.parse, urllib.request

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data")
OUT = os.path.expanduser("~/ox/oxdata/same-name-master-function/sources/wikidata_name_items.csv")
UA = "oxjob2844-same-name/1.0 (OpenAlex research; https://openalex.org)"


def cap(n):
    return "-".join(p[:1].upper() + p[1:] for p in n.split("-"))


names = set()
for r in csv.DictReader(open(f"{DATA}/catalan_candidates.csv", encoding="utf-8")):
    names |= {cap(r["a"]), cap(r["b"])}
names = sorted(names)
rows = []
STEP = 40
for k in range(0, len(names), STEP):
    vals = " ".join(f'"{n}"@{lang}' for n in names[k:k + STEP] for lang in ("mul", "ca", "es", "en"))
    q = f"""SELECT ?l ?i (GROUP_CONCAT(DISTINCT STRAFTER(STR(?lang), "entity/")) AS ?langs)
       (GROUP_CONCAT(DISTINCT STRAFTER(STR(?s), "entity/")) AS ?p460)
       (GROUP_CONCAT(DISTINCT STRAFTER(STR(?d), "entity/")) AS ?p1889) WHERE {{
      VALUES ?l {{ {vals} }}
      VALUES ?cls {{ wd:Q202444 wd:Q12308941 wd:Q11879590 wd:Q3409032 }}
      ?i rdfs:label ?l ; wdt:P31 ?cls .
      OPTIONAL {{ ?i wdt:P407 ?lang }}
      OPTIONAL {{ {{ ?i wdt:P460 ?s }} UNION {{ ?s wdt:P460 ?i }} }}
      OPTIONAL {{ {{ ?i wdt:P1889 ?d }} UNION {{ ?d wdt:P1889 ?i }} }}
    }} GROUP BY ?l ?i"""
    for attempt in range(4):
        try:
            req = urllib.request.Request("https://query.wikidata.org/sparql",
                                         data=urllib.parse.urlencode({"query": q}).encode(),
                                         headers={"Accept": "text/csv", "User-Agent": UA})
            text = urllib.request.urlopen(req, timeout=180).read().decode("utf-8")
            break
        except Exception as e:
            print("retry", k, e); time.sleep(10 * (attempt + 1))
    else:
        raise SystemExit(f"batch {k} failed")
    for r in list(csv.reader(text.splitlines()))[1:]:
        if len(r) == 5:
            rows.append([r[0], r[1].rsplit("/", 1)[-1], r[2], r[3], r[4]])
    print(k + STEP, "names,", len(rows), "items", flush=True)
    time.sleep(1)
seen, out = set(), []
for r in rows:
    if (r[0], r[1]) not in seen:
        seen.add((r[0], r[1])); out.append(r)
with open(OUT, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f); w.writerow(["name", "item", "langs", "p460", "p1889"]); w.writerows(out)
print(len(out), "name-item rows ->", OUT)
