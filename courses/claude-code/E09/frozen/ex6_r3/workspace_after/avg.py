def average(numbers):
    """Return the average of a list of numbers."""
    if not numbers:
        raise ValueError("average() requires a non-empty list")
    return sum(numbers) / len(numbers)
