def total(items):
    """Sum of qty * price over a list of {"qty": int, "price": float}."""
    return round(sum(i["qty"] * i["price"] for i in items), 2)


def format_price(amount):
    return f"${amount:.2f}"
