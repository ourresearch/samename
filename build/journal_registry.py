"""Family 2 of compare_journal (oxjob #3511): a table of every known title of every journal source.

Each OpenAlex source (journal, conference, book series; not ebook platforms or repositories, whose names are
publishers) gives its display name and alternate titles; NLM's catalogue gives its full title, MEDLINE and ISO 4
abbreviations, joined to a source by ISSN; a source merged as a duplicate gives its name to the surviving source.
Each name is keyed by compare_journal's own tokens (cleaned, folded, stop words out), so 'J. Am. Chem. Soc.' and its
spellings meet. Output: key <TAB> source ids (comma-separated), gzip.
  python3 build/journal_registry.py <pools dir> <out .tsv.gz>
Pools come from #3511 work/gold/pull_pools.py (OpenAlex sources: CC0; NLM catalogue: public domain).
"""
import collections
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from samename.journal import registry_key as key  # noqa: E402

KEEP = {"journal", "conference", "book series", "other"}


def main(pools, out):
    load = lambda n: (json.loads(l) for l in open(os.path.join(pools, n + ".jsonl"), encoding="utf-8"))  # noqa: E731
    names = collections.defaultdict(set)
    by_issn = collections.defaultdict(set)
    kept = set()
    for r in load("sources"):
        if r["type"] not in KEEP:
            continue
        sid = str(r["id"])
        kept.add(sid)
        alts = r.get("alternate_titles")
        alts = json.loads(alts) if isinstance(alts, str) else (alts or [])
        for n in [r["display_name"]] + [a for a in alts if a]:
            names[n].add(sid)
        issns = r.get("issns")
        for i in (json.loads(issns) if isinstance(issns, str) else (issns or [])):
            by_issn[i].add(sid)
    for r in load("nlm"):
        sids = set().union(*(by_issn.get(i, set()) for i in (r.get("issn_print"), r.get("issn_online")) if i))
        for n in (r.get("title"), r.get("med_abbr"), r.get("iso_abbr")):
            if n:
                names[n] |= sids
    for r in load("merged"):
        if str(r["winner_id"]) in kept and r.get("loser_name"):
            names[r["loser_name"]].add(str(r["winner_id"]))
    keys = collections.defaultdict(set)
    for i, (n, sids) in enumerate(names.items()):
        k = key(n)
        if k and sids:
            keys[k] |= sids
        if i % 100000 == 0:
            print(i, "names", file=sys.stderr)
    with gzip.open(out, "wt", encoding="utf-8") as f:
        for k in sorted(keys):
            f.write(f"{k}\t{','.join(sorted(keys[k]))}\n")
    print(f"{len(names)} names, {len(keys)} keys -> {out}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
