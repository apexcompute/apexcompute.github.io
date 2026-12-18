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
        self.assertEqual(count_words("The, the. THE!")["the"], 3)

    def test_empty(self):
        self.assertEqual(count_words(""), Counter())


class TestTopN(unittest.TestCase):
    def test_order_and_limit(self):
        self.assertEqual(top_n(Counter({"a": 1, "b": 3, "c": 2}), 2),
                         [("b", 3), ("c", 2)])

    def test_tie_breaks_alphabetically(self):
        self.assertEqual(top_n(Counter({"b": 1, "a": 1}), 2),
                         [("a", 1), ("b", 1)])

    def test_n_larger_than_size(self):
        self.assertEqual(len(top_n(Counter({"a": 1}), 5)), 1)


class TestMain(unittest.TestCase):
    def run_main(self, text, *args):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write(text)
        try:
            out = StringIO()
            with redirect_stdout(out):
                code = main([f.name, *args])
            return code, out.getvalue()
        finally:
            os.unlink(f.name)

    def test_output(self):
        code, out = self.run_main("x y x z x y", "2")
        self.assertEqual(code, 0)
        self.assertEqual(out, "x 3\ny 2\n")

    def test_no_args(self):
        self.assertEqual(main([]), 2)


if __name__ == "__main__":
    unittest.main()
