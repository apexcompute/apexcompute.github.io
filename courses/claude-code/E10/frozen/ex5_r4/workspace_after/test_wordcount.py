import os
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO

from wordcount import count_words, top_n, main


class TestCountWords(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(count_words("a b a"), Counter({"a": 2, "b": 1}))

    def test_case_and_punctuation(self):
        self.assertEqual(count_words("The the, THE!"), Counter({"the": 3}))

    def test_empty(self):
        self.assertEqual(count_words(""), Counter())


class TestTopN(unittest.TestCase):
    def test_order(self):
        self.assertEqual(top_n(Counter({"a": 1, "b": 3, "c": 2}), 2),
                         [("b", 3), ("c", 2)])

    def test_ties_alphabetical(self):
        self.assertEqual(top_n(Counter({"b": 1, "a": 1}), 2),
                         [("a", 1), ("b", 1)])

    def test_n_larger_than_size(self):
        self.assertEqual(len(top_n(Counter({"a": 1}), 5)), 1)


class TestMain(unittest.TestCase):
    def run_main(self, text):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write(text)
        try:
            out = StringIO()
            with redirect_stdout(out):
                code = main([f.name])
        finally:
            os.unlink(f.name)
        return code, out.getvalue().splitlines()

    def test_prints_top_five(self):
        code, lines = self.run_main("a a a b b c c d e f g")
        self.assertEqual(code, 0)
        self.assertEqual(lines, ["a 3", "b 2", "c 2", "d 1", "e 1"])

    def test_sample_file(self):
        path = os.path.join(os.path.dirname(__file__), "sample.txt")
        out = StringIO()
        with redirect_stdout(out):
            main([path])
        self.assertEqual(out.getvalue().splitlines()[0], "the 4")

    def test_bad_usage(self):
        self.assertEqual(main([]), 2)


if __name__ == "__main__":
    unittest.main()
