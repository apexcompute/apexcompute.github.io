from inventory import low_stock, out_of_stock
from prices import apply_discount

ITEMS = [{"name": "a", "qty": 0}, {"name": "b", "qty": 3}, {"name": "c", "qty": 10}]


def test_low_stock():
    assert low_stock(ITEMS) == ["a", "b"]
    assert low_stock(ITEMS, threshold=0) == ["a"]


def test_out_of_stock():
    assert out_of_stock(ITEMS) == ["a"]
    assert out_of_stock([]) == []


def test_apply_discount():
    assert apply_discount(200, 10) == 180.0
    assert apply_discount(100, 0) == 100.0
    assert apply_discount(100, 100) == 0.0
    assert apply_discount(80, 25) == 60.0


if __name__ == "__main__":
    test_low_stock()
    test_out_of_stock()
    test_apply_discount()
    print("ok")
