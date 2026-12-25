def total(items):
    """Sum of qty * price over a list of {"qty": int, "price": float}."""
    return round(sum(i["qty"] * i["price"] for i in items), 2)


def apply_discount(total, percent):
    """Return total after applying a percent discount (0-100)."""
    if percent < 0 or percent > 100:
        raise ValueError("percent must be between 0 and 100")
    return round(total * (1 - percent / 100), 2)
