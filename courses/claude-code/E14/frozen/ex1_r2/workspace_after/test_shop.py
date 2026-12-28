from prices import apply_discount
from inventory import out_of_stock

assert apply_discount(200, 10) == 180.0
assert apply_discount(100, 0) == 100.0
assert apply_discount(100, 100) == 0.0
assert apply_discount(19.98, 50) == 9.99

items = [{"name": "a", "qty": 0}, {"name": "b", "qty": 3}, {"name": "c", "qty": 0}]
assert out_of_stock(items) == ["a", "c"]
assert out_of_stock([{"name": "b", "qty": 1}]) == []
assert out_of_stock([]) == []
print("all tests passed")
