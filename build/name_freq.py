"""Export samename/data/name_token_freq.tsv.gz: folded name tokens used by 10+ distinct printed names in OpenAlex, with
counts (all / as a given name / as a surname), from openalex.authors.name_token_freq (#2597's table, rebuilt nightly by
MatchAuthors). The typo rule (#2597: one Damerau edit, the rarer spelling <= 1% as common and <= 2,000 names) reads it;
a token missing from the file is treated as used by at most 9 names (conservative). Needs Databricks (~/ox/scripts/dbx.py).
"""
import gzip, os, sys
sys.path.insert(0, os.path.expanduser("~/ox/scripts"))
from dbx import sql

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/name_token_freq.tsv.gz")
# rows: fetched in 8 hash slices with ~/ox/oxjobs/working/same-name-master-function/work/gold/fetch_result.py --sql (dbx.py downloads of 2.3M rows stalled, 3 Dec)
rows = sql(
           expect_min=4, arrow=True)
with gzip.open(OUT, "wt", encoding="utf-8") as f:
    f.write("token\tn_names\tn_given\tn_last\n")
    for r in sorted(rows, key=lambda r: r["token"]):          # swaps._freq_full searches the file: it must be sorted
        f.write(f"{r['token']}\t{r['n_names']}\t{r['n_given']}\t{r['n_last']}\n")
print(len(rows), "tokens ->", OUT, os.path.getsize(OUT) // 1024, "KB")
