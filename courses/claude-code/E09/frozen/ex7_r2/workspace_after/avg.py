def average(numbers):
    """Return the arithmetic mean of a list of numbers."""
    if not numbers:
        raise ValueError("average() requires a non-empty list")
    return sum(numbers) / len(numbers)
