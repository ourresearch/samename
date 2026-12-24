"""SortedTable (oxjob #3973): the searched files are sorted, and every kind of lookup answers as a dict would."""
import gzip
import os

import pytest

from samename.text import DATA, SortedTable


@pytest.mark.parametrize("name,header", [("name_token_freq", True), ("jmnedict_names", False), ("jmnedict_kinds", False)])
def test_file_is_sorted_and_found(name, header):
    data = gzip.open(os.path.join(DATA, name + ".tsv.gz")).read()
    rows = data.splitlines()[1 if header else 0:]
    keys = [r.split(b"\t", 1)[0] for r in rows]
    assert all(a < b for a, b in zip(keys, keys[1:]))          # strictly: sorted, no duplicates
    t = SortedTable(data, header)
    for r in rows[:50] + rows[::997] + rows[-50:]:
        k, v = r.decode().split("\t", 1)
        assert t.get(k) == v and k in t
        assert t.get(k + "\x01") is None


def test_edges():
    t = SortedTable("k\tv\nb\t1\nbb\t2\nd\t3".encode(), header=True)
    assert [t.get(x) for x in ("a", "b", "ba", "bb", "c", "d", "e", "", "k")] == [None, "1", None, "2", None, "3", None, None, None]
    assert t and not SortedTable(b"k\tv\n", header=True)
