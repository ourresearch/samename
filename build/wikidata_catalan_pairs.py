"""Fetch every Catalan / Castilian given-name pair Wikidata states (oxjob #2844).

A pair is a given-name item whose language of work or name (P407) is Catalan (Q7026) and a given-name item whose P407
is Spanish (Q1321), linked by "said to be the same as" (P460) in either direction; "different from" (P1889) between
them is returned too. Given-name items: instances of Q202444, Q12308941 (male), Q11879590 (female), Q3409032 (unisex).
Source: Wikidata (CC0 1.0), query.wikidata.org. Output: ~/ox/oxdata/same-name-master-function/sources/
wikidata_catalan_castilian_pairs.csv (ca_item, ca_label, ca_class, es_item, es_label, es_class, p1889).
"""
import csv, os, urllib.parse, urllib.request

OUT = os.path.expanduser("~/ox/oxdata/same-name-master-function/sources/wikidata_catalan_castilian_pairs.csv")
UA = "oxjob2844-same-name/1.0 (OpenAlex research; https://openalex.org)"
Q = """SELECT DISTINCT ?ca ?caL ?caC ?es ?esL ?esC ?diff WHERE {
  VALUES ?caC { wd:Q202444 wd:Q12308941 wd:Q11879590 wd:Q3409032 }
  VALUES ?esC { wd:Q202444 wd:Q12308941 wd:Q11879590 wd:Q3409032 }
  ?ca wdt:P31 ?caC ; wdt:P407 wd:Q7026 .
  { ?ca wdt:P460 ?es } UNION { ?es wdt:P460 ?ca }
  ?es wdt:P31 ?esC ; wdt:P407 wd:Q1321 .
  FILTER(?ca != ?es)
  OPTIONAL { ?ca rdfs:label ?caL FILTER(LANG(?caL) = "mul") }
  OPTIONAL { ?es rdfs:label ?esL FILTER(LANG(?esL) = "mul") }
  BIND(EXISTS { { ?ca wdt:P1889 ?es } UNION { ?es wdt:P1889 ?ca } } AS ?diff)
}"""
req = urllib.request.Request("https://query.wikidata.org/sparql", data=urllib.parse.urlencode({"query": Q}).encode(),
                             headers={"Accept": "text/csv", "User-Agent": UA})
rows = list(csv.reader(urllib.request.urlopen(req, timeout=300).read().decode("utf-8").splitlines()))
q = lambda u: u.rsplit("/", 1)[-1]
with open(OUT, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["ca_item", "ca_label", "ca_class", "es_item", "es_label", "es_class", "p1889"])
    for r in rows[1:]:
        if len(r) == 7:
            w.writerow([q(r[0]), r[1], q(r[2]), q(r[3]), r[4], q(r[5]), r[6]])
print(len(rows) - 1, "pairs ->", OUT)
