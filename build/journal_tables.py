"""Tables for compare_journal (oxjob #3511), from public data:
  NLM catalogue (US National Library of Medicine; public domain): full title + ISO 4 abbreviation of 42K journals,
    pulled into ~/ox/oxdata/same-journal-master-function/pools/nlm.jsonl from openalex.sources.nlm_catalog.
  OpenAlex sources (CC0): display names, ~/ox/oxdata/same-journal-master-function/pools/sources.jsonl.
Writes
  samename/data/journal_abbr.tsv    abbreviation -> full word pairs that are not plain cut-offs (Natl -> national,
                                    Jpn -> japan, J -> journal), seen >= 2 times in NLM title / ISO pairs
  samename/data/journal_abbr_tokens.txt  words NLM uses as abbreviations (>= 2 times); compare_journal reads one as an
                                         abbreviation when it is also rare as a whole word (< 100 source names)
  samename/data/journal_words.tsv   words of OpenAlex source display names seen >= 5 times (a word printed in full,
                                    so not read as an abbreviation unless printed with a full stop)
  python3 build/journal_tables.py
"""
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from samename.journal import STOP, _words  # noqa: E402

POOLS = os.path.expanduser("~/ox/oxdata/same-journal-master-function/pools")
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data")


def toks(s):
    return [t for t in _words(re.sub(r"\(.*?\)", " ", s)) if t not in STOP]


pairs = collections.Counter()
abbr_use, title_use = collections.Counter(), collections.Counter()
for line in open(f"{POOLS}/nlm.jsonl", encoding="utf-8"):
    r = json.loads(line)
    if not r["title"] or not r["iso_abbr"]:
        continue
    t, a = toks(r["title"]), toks(r["iso_abbr"])
    title_use.update(set(t))
    if len(t) != len(a) or not all(x[0] == y[0] for x, y in zip(a, t)):
        continue
    for x, y in zip(a, t):
        if x != y and x.isalpha():
            abbr_use[x] += 1
            if len(x) == 1 or not y.startswith(x):
                pairs[(x, y)] += 1
with open(f"{DATA}/journal_abbr.tsv", "w", encoding="utf-8") as f:
    f.write("abbr\tword\tn\n")
    for (x, y), n in sorted(pairs.items()):
        if n >= (3 if len(x) == 1 else 2):
            f.write(f"{x}\t{y}\t{n}\n")
with open(f"{DATA}/journal_abbr_tokens.txt", "w", encoding="utf-8") as f:   # used only as abbreviations in NLM
    f.write("\n".join(sorted(x for x, n in abbr_use.items() if n >= 2 and len(x) > 1)) + "\n")

words = collections.Counter()
for line in open(f"{POOLS}/sources.jsonl", encoding="utf-8"):
    r = json.loads(line)
    for w in set(_words(r["display_name"] or "")):
        words[w] += 1
with open(f"{DATA}/journal_words.tsv", "w", encoding="utf-8") as f:
    for w, n in sorted(words.items()):
        if n >= 5 and w.isalpha():
            f.write(f"{w}\t{n}\n")
print("abbr pairs", sum(1 for n in pairs.values() if n >= 2), "words", sum(1 for w, n in words.items() if n >= 5))
