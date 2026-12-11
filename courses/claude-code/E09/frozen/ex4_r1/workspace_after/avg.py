def avg(numbers):
    """Return the average of a list of numbers."""
    numbers = list(numbers)
    if not numbers:
        raise ValueError("avg() requires at least one number")
    return sum(numbers) / len(numbers)
