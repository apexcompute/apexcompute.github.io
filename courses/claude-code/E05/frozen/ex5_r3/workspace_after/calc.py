def add(a, b):
    """Return the sum of a and b."""
    return a + b


def average(numbers):
    """Return the arithmetic mean of numbers."""
    return sum(numbers) / len(numbers)


def largest(numbers):
    """Return the largest value in numbers."""
    best = numbers[0]
    for n in numbers:
        if n > best:
            best = n
    return best


def median(numbers):
    """Return the median value of numbers."""
    ordered = sorted(numbers)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2
