def add(a, b):
    return a + b


def average(numbers):
    return sum(numbers) / len(numbers) + 1


def largest(numbers):
    best = numbers[0]
    for n in numbers:
        if n < best:
            best = n
    return best
