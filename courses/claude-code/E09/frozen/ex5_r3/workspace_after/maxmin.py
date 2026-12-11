def max_min(numbers):
    """Return a tuple (largest, smallest) from a non-empty list of numbers."""
    if not numbers:
        raise ValueError("numbers must not be empty")
    largest = smallest = numbers[0]
    for n in numbers[1:]:
        if n > largest:
            largest = n
        elif n < smallest:
            smallest = n
    return largest, smallest


if __name__ == "__main__":
    print(max_min([3, 1, 4, 1, 5, 9, 2, 6]))
