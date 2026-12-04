"""Discounts: spend-and-save coupons and a member discount. They don't stack; the better one for the customer wins."""

FULL_REDUCTION = [      # spend-and-save tiers: (spend at least, save), highest first
    (500, 80),
    (300, 45),
    (200, 30),
]
MEMBER_RATE = 0.95      # members pay 95%


def full_reduction(amount: float) -> float:
    """How much the spend-and-save tiers take off; an order uses only the highest tier it reaches."""
    for threshold, cut in FULL_REDUCTION:
        if amount >= threshold:
            return cut
    return 0


def member_discount(amount: float, is_member: bool) -> float:
    """How much a member saves; 0 for non-members."""
    if not is_member:
        return 0
    return round(amount * (1 - MEMBER_RATE), 2)


def best_price(amount: float, is_member: bool) -> tuple[float, str]:
    """Return (amount after the discount, which discount). Only one discount is used: the one that saves more."""
    a = full_reduction(amount)
    b = member_discount(amount, is_member)
    if a == 0 and b == 0:
        return amount, "no discount"
    if a >= b:
        return round(amount - a, 2), f"spend and save {a:g} dollars"
    return round(amount - b, 2), "member 5% off"
