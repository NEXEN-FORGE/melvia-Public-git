from dataclasses import dataclass
from decimal import Decimal

from core.models import SiteSettings

from .models import Coupon


@dataclass
class Quote:
    subtotal: int
    discount: int
    shipping_fee: int
    total: int
    free_shipping: bool
    free_shipping_reason: str = ""
    remaining_for_free: int = 0
    seasonal_discount: int = 0
    coupon_discount: int = 0


def compute_quote(subtotal: int, coupon: Coupon | None, cfg: SiteSettings | None = None,
                  occasion_discount_percent: int | None = None) -> Quote:
    """Calculate event discount first, then coupon; shipping threshold uses the undiscounted subtotal."""
    cfg = cfg or SiteSettings.load()
    if occasion_discount_percent is None:
        from core.themes import get_current_seasonal_discount_percent
        occasion_discount_percent = get_current_seasonal_discount_percent()
    try:
        occasion_discount_percent = max(0, min(int(occasion_discount_percent or 0), 50))
    except (TypeError, ValueError):
        occasion_discount_percent = 0
    seasonal_discount = int(Decimal(subtotal) * Decimal(occasion_discount_percent) / 100)
    after_seasonal = max(0, subtotal - seasonal_discount)
    coupon_discount = 0
    if coupon is not None:
        if coupon.type == Coupon.PERCENT:
            pct = min(Decimal(str(coupon.value)), Decimal(100))
            coupon_discount = int(Decimal(after_seasonal) * pct / 100)  # floor to whole toman
            if coupon.max_discount:
                coupon_discount = min(coupon_discount, coupon.max_discount)
        elif coupon.type == Coupon.FIXED:
            coupon_discount = min(int(coupon.value), after_seasonal)
    discount = min(subtotal, seasonal_discount + coupon_discount)
    shipping = cfg.shipping_fee if subtotal > 0 else 0
    free, reason = False, ""
    if subtotal > 0 and cfg.free_shipping_threshold and subtotal >= cfg.free_shipping_threshold:
        shipping, free, reason = 0, True, "threshold"
    if subtotal > 0 and coupon is not None and coupon.type == Coupon.FREE_SHIPPING:
        shipping, free, reason = 0, True, reason or "coupon"
    remaining = 0
    if subtotal > 0 and not free and cfg.free_shipping_threshold:
        remaining = max(0, cfg.free_shipping_threshold - subtotal)
    return Quote(subtotal, discount, shipping, subtotal - discount + shipping, free, reason, remaining,
                 seasonal_discount, coupon_discount)
