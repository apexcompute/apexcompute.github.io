import os
import unittest
from collections import Counter

from wordcount import count_words, top_n, main

HERE = os.path.dirname(os.path.abspath(__file__))


class TestCountWords(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(count_words("a b a"), Counter({"a": 2, "b": 1}))

    def test_case_and_punctuation(self):
        self.assertEqual(count_words("The the, THE!"), Counter({"the": 3}))

    def test_empty(self):
        self.assertEqual(count_words(""), Counter())


class TestTopN(unittest.TestCase):
    def test_order_and_limit(self):
        self.assertEqual(top_n(Counter({"a": 1, "b": 3, "c": 2}), 2), [("b", 3), ("c", 2)])

    def test_ties_alphabetical(self):
        self.assertEqual(top_n(Counter({"b": 1, "a": 1}), 2), [("a", 1), ("b", 1)])

    def test_fewer_than_n(self):
        self.assertEqual(top_n(Counter({"a": 1}), 5), [("a", 1)])


class TestMain(unittest.TestCase):
    def test_sample(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main([os.path.join(HERE, "sample.txt")])
        self.assertEqual(rc, 0)
        self.assertEqual(
            buf.getvalue().splitlines(),
            ["the 4", "a 2", "cat 2", "dog 2", "on 2"],
        )

    def test_bad_usage(self):
        self.assertEqual(main([]), 2)


if __name__ == "__main__":
    unittest.main()
