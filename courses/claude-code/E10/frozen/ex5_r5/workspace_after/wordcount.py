import re
import sys
from collections import Counter


def count_words(text):
    return Counter(re.findall(r"[a-z0-9']+", text.lower()))


def top_n(counts, n):
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print("usage: wordcount.py FILE [N]", file=sys.stderr)
        return 2
    n = int(argv[1]) if len(argv) > 1 else 10
    with open(argv[0], encoding="utf-8") as f:
        counts = count_words(f.read())
    for word, c in top_n(counts, n):
        print(f"{word} {c}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
