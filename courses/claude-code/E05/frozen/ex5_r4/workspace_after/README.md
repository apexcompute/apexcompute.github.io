# calc

A very small Python module, used for examples.

## Usage

Import the functions from `calc`:

```python
from calc import add, average, largest, median

add(2, 3)             # 5
average([2, 4, 6])    # 4.0
largest([3, 9, 1])    # 9
median([4, 1, 3, 2])  # 2.5
```

`average`, `largest` and `median` expect a non-empty sequence of numbers.

Run the tests with `python -m unittest`.
