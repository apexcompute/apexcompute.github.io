"""Daily report: sum up one day's orders in a few lines, written to a text file under reports/."""
from collections import Counter
from pathlib import Path


def daily_summary(orders: list[dict]) -> dict:
    """Number of orders, sales (with shipping), total shipping, orders per region."""
    return {
        "orders": len(orders),
        "sales": round(sum(o["total"] for o in orders), 2),
        "shipping": sum(o["shipping"] for o in orders),
        "by_region": dict(Counter(o["region"] for o in orders)),
    }


def write_report(day: str, orders: list[dict], folder: str = "reports") -> Path:
    """Write reports/<day>.txt and return its path."""
    s = daily_summary(orders)
    lines = [f"Daily report {day}", f"Orders: {s['orders']}", f"Sales: {s['sales']} dollars",
             f"Shipping total: {s['shipping']} dollars"]
    lines += [f"  {r}: {n} orders" for r, n in sorted(s["by_region"].items())]
    path = Path(folder) / f"{day}.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
