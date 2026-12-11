def avg(numbers):
    """Return the average of a list of numbers."""
    if not numbers:
        raise ValueError("avg() requires a non-empty list")
    return sum(numbers) / len(numbers)
