from prices import apply_discount
from inventory import out_of_stock


def test_apply_discount():
    assert apply_discount(200, 25) == 150.0
    assert apply_discount(100, 0) == 100
    assert apply_discount(100, 100) == 0
    assert apply_discount(19.99, 10) == 17.99


def test_out_of_stock():
    items = [
        {"name": "apple", "qty": 0},
        {"name": "pear", "qty": 2},
        {"name": "fig", "qty": 0},
    ]
    assert out_of_stock(items) == ["apple", "fig"]
    assert out_of_stock([{"name": "pear", "qty": 1}]) == []
    assert out_of_stock([]) == []


if __name__ == "__main__":
    test_apply_discount()
    test_out_of_stock()
    print("all tests passed")
