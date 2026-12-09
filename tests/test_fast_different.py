"""The fast DIFFERENT gate (FEATURES['fast_different'], oxjob #2818 / #2844, 9 Dec 2026) never changes an answer.

compare() answers two Latin names DIFFERENT at once when they share no gate key (_gate_keys). That is only right if
every rule of _surname_rel gives its two words a shared key in _word_keys. Two checks:
1. word level: every word pair _surname_rel relates shares a key (words from every case in these tests and the fixture);
2. name level: compare() gives the same Result with the gate on and off, on every case and on
   data/fast_different_pairs.tsv (pairs drawn from #2844's ORCID gold set and OpenAlex bylines, mostly near misses).
A new _surname_rel rule without a key fails check 1 (or 2) here: add its key to _word_keys."""
import itertools
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import samename  # noqa: E402
from samename import FEATURES, compare, _parts, _surname_rel, _word_keys, tokens  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # the other test modules, whichever folder the runner starts in


def _pairs():
    out = []
    for mod in ("test_compare", "test_xh", "test_catalan"):
        m = __import__(mod)
        for name in ("CASES", "JOIN", "KEEP_APART", "SAME", "APART"):
            out += [(c[0], c[1]) for c in getattr(m, name, []) if isinstance(c[0], str) and isinstance(c[1], str)]
    with open(os.path.join(HERE, "data", "fast_different_pairs.tsv"), encoding="utf-8") as f:
        out += [tuple(line.rstrip("\n").split("\t")[:2]) for line in f if "\t" in line and not line.startswith("#")]
    return out


def _full(a, b):
    FEATURES["fast_different"] = False
    try:
        return compare(a, b)
    finally:
        FEATURES["fast_different"] = True


def _words(n):
    ws = _parts(n)[0]
    return set(ws) | set(tokens(n)) | {ws[i] + ws[i + 1] for i in range(len(ws) - 1)}


def test_every_surname_relation_shares_a_key():
    missed = []
    for a, b in _pairs():
        for x, y in itertools.product(_words(a), _words(b)):
            if _surname_rel(x, y)[0] is not None and _word_keys(x).isdisjoint(_word_keys(y)):
                missed.append((a, b, x, y, _surname_rel(x, y)[1]))
    assert not missed, missed[:20]


def test_gate_never_changes_an_answer():
    diff = []
    for a, b in _pairs():
        fast, full = compare(a, b), _full(a, b)
        if fast != full:
            diff.append((a, b, fast, full))
    assert not diff, diff[:20]


def test_gate_answers_cross_script_pairs_in_full():
    # the gate only ever answers Latin vs Latin; a pair in two scripts always takes the full path
    assert compare("강동준", "Dong-Jun Kang").level != "DIFFERENT"
    assert compare("李娜", "Li Na").level != "DIFFERENT"
    assert samename._gate_keys("Đorđe Petrović") is None


if __name__ == "__main__":
    test_every_surname_relation_shares_a_key()
    test_gate_never_changes_an_answer()
    test_gate_answers_cross_script_pairs_in_full()
    print("ok")
