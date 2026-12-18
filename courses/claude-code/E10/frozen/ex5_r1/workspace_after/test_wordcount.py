from collections import Counter

import wordcount


def test_count_words_basic():
    assert wordcount.count_words("the cat the") == Counter({"the": 2, "cat": 1})


def test_count_words_case_and_punctuation():
    assert wordcount.count_words("Hi, hi! HI.") == Counter({"hi": 3})


def test_count_words_empty():
    assert wordcount.count_words("") == Counter()


def test_top_n_order_and_ties():
    counts = Counter({"b": 2, "a": 2, "c": 5, "d": 1})
    assert wordcount.top_n(counts, 3) == [("c", 5), ("a", 2), ("b", 2)]


def test_top_n_larger_than_size():
    assert wordcount.top_n(Counter({"a": 1}), 5) == [("a", 1)]


def test_main_prints_top_five(tmp_path, capsys):
    f = tmp_path / "t.txt"
    f.write_text("a a a b b c c d e f g")
    assert wordcount.main([str(f)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines == ["a 3", "b 2", "c 2", "d 1", "e 1"]


def test_main_usage_error(capsys):
    assert wordcount.main([]) == 2
