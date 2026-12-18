import re
import sys
from collections import Counter


def count_words(text):
    """Return a Counter of lowercase word frequencies in text."""
    return Counter(re.findall(r"[a-z0-9']+", text.lower()))


def top_n(counts, n=5):
    """Return the n most common (word, count) pairs; ties sorted alphabetically."""
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: wordcount.py FILE", file=sys.stderr)
        return 2
    with open(argv[0], encoding="utf-8") as f:
        text = f.read()
    for word, c in top_n(count_words(text), 5):
        print(f"{word} {c}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
