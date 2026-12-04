from django import template

register = template.Library()
_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


@register.filter
def fa(value):
    """Latin digits -> Persian digits."""
    return str(value).translate(_DIGITS)


@register.filter
def toman(value):
    try:
        n = int(value)
    except (TypeError, ValueError):
        return ""
    return f"{n:,}".replace(",", "٬").translate(_DIGITS) + " تومان"


@register.filter
def number(value):
    try:
        return f"{int(value):,}".replace(",", "٬").translate(_DIGITS)
    except (TypeError, ValueError):
        return ""


@register.filter
def get_item(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None


@register.filter
def coarse_timesince(value):
    """Relative time in days/hours only (no minutes)."""
    from core.temporal import coarse_time_since
    return coarse_time_since(value)


@register.filter
def occasion_price(value, percent):
    """Apply the active occasion discount to a displayed integer price."""
    try:
        amount = max(0, int(value))
        pct = max(0, min(int(percent or 0), 50))
    except (TypeError, ValueError):
        return value
    return amount * (100 - pct) // 100
