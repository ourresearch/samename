"""Build samename/data/han_surnames.txt: Han surname characters, from the first character of Han-only bylines in the
#2844 set X (two seats of one work, one in Han script); kept if seen 30+ times. Used by samename.dialect for Latin <->
Latin dialect surnames (Chan / Chen / Tan for 陳)."""
import collections, csv, os, re
X = os.path.expanduser("~/ox/oxdata/same-name-master-function/gold/X_m50.tsv")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/han_surnames.txt")
HAN = re.compile(r"[㐀-鿿]")
c = collections.Counter()
csv.field_size_limit(10 ** 7)
for r in csv.DictReader(open(X, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
    for nm in (r.get("a") or "", r.get("b") or ""):
        if re.fullmatch(r"[㐀-鿿\s,，·]+", nm):
            ch = HAN.findall(nm)
            if 2 <= len(ch) <= 4:
                c[ch[0]] += 1
keep = [ch for ch, n in c.most_common() if n >= 30]
open(OUT, "w", encoding="utf-8").write("\n".join(keep) + "\n")
print(len(keep), "surname characters ->", OUT)
