"""Shipping: free base shipping over a set amount; extra charges for heavy orders and remote regions."""
import math

BASE_FEE = 8            # base shipping fee (dollars)
FREE_OVER = 99          # 99 dollars or more after discounts: no base fee
FREE_WEIGHT_KG = 5      # no weight charge up to 5 kg
PER_KG = 2              # 2 dollars per kg over 5 kg; part of a kg counts as a whole kg
REMOTE_REGIONS = {"Alaska", "Hawaii", "Puerto Rico"}
REMOTE_FEE = 15         # remote regions add 15 dollars per order, even when the base fee is waived


def weight_fee(weight_kg: float) -> int:
    """Weight charge: only the part over 5 kg, rounded up to whole kg."""
    over = max(0.0, weight_kg - FREE_WEIGHT_KG)
    return math.ceil(over) * PER_KG


def shipping_fee(amount: float, weight_kg: float, region: str) -> int:
    """The shipping fee of one order. amount is the goods amount after discounts."""
    fee = 0 if amount >= FREE_OVER else BASE_FEE
    fee += weight_fee(weight_kg)
    if region in REMOTE_REGIONS:
        fee += REMOTE_FEE
    return fee
