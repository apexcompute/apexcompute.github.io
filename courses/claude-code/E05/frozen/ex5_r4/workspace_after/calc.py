def add(a, b):
    """Return the sum of a and b."""
    return a + b


def average(numbers):
    """Return the arithmetic mean of a non-empty sequence of numbers."""
    return sum(numbers) / len(numbers)


def largest(numbers):
    """Return the largest value in a non-empty sequence of numbers."""
    best = numbers[0]
    for n in numbers:
        if n > best:
            best = n
    return best


def median(numbers):
    """Return the median of a non-empty sequence of numbers."""
    s = sorted(numbers)
    mid = len(s) // 2
    if len(s) % 2:
        return s[mid]
    return (s[mid - 1] + s[mid]) / 2
