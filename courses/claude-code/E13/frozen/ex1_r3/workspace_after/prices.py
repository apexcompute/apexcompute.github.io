def total(items):
    """Sum of qty * price over a list of {"qty": int, "price": float}."""
    return round(sum(i["qty"] * i["price"] for i in items), 2)


def apply_discount(total, percent):
    """Return total after applying a percent discount (e.g. 10 for 10%)."""
    return round(total * (1 - percent / 100), 2)
