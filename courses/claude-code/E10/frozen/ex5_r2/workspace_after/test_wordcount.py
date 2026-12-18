import os
from wordcount import count_words, top_n, main

SAMPLE = os.path.join(os.path.dirname(__file__), "sample.txt")


def test_count_words():
    c = count_words("The cat, the DOG. the end")
    assert c["the"] == 3 and c["cat"] == 1 and c["dog"] == 1


def test_count_empty():
    assert not count_words("")


def test_top_n_order_and_ties():
    c = count_words("b a a c c")
    assert top_n(c, 2) == [("a", 2), ("c", 2)]


def test_top_n_larger_than_size():
    assert len(top_n(count_words("x y"), 5)) == 2


def test_main(capsys):
    assert main([SAMPLE]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "the 4"
    assert len(lines) == 5


def test_main_usage():
    assert main([]) == 2
