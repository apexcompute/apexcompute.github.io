def low_stock(items, threshold=5):
    """Names of the items whose qty is at or below threshold."""
    return [i["name"] for i in items if i["qty"] <= threshold]


def out_of_stock(items):
    """Names of the items whose qty is 0."""
    return [i["name"] for i in items if i["qty"] == 0]
