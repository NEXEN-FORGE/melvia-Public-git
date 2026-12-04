"""Human-readable relative timestamps without minute-level precision."""
from __future__ import annotations

from django.utils import timezone


_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def coarse_time_since(value, now=None) -> str:
    """Return a Persian relative age in days or hours; never show minutes.

    Under one hour, use a neutral phrase rather than exposing minute precision.
    """
    if not value:
        return ""
    now = now or timezone.now()
    if timezone.is_naive(value):
        value = timezone.make_aware(value, timezone.get_current_timezone())
    if timezone.is_naive(now):
        now = timezone.make_aware(now, timezone.get_current_timezone())
    seconds = max(0, int((now - value).total_seconds()))
    hours = seconds // 3600
    if hours >= 24:
        days = hours // 24
        return f"{days}".translate(_FA_DIGITS) + " روز پیش"
    if hours >= 1:
        return f"{hours}".translate(_FA_DIGITS) + " ساعت پیش"
    return "کمتر از یک ساعت پیش"
