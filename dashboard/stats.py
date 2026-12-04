from datetime import datetime, time, timedelta

from django.utils import timezone

from catalog.models import Product, ProductVariant
from core.models import SiteSettings
from orders.models import Order
from support.models import Ticket


def sales_qs():
    """Orders that count as sales (everything except cancelled)."""
    return Order.objects.exclude(status=Order.CANCELLED)


def low_stock(limit=None):
    cfg = SiteSettings.load()
    th = cfg.low_stock_threshold
    items = []
    # Draft samples are not sellable inventory and should not trigger stock warnings.
    for p in Product.objects.filter(status=Product.ACTIVE).prefetch_related("variants"):
        if p.has_variants:
            for v in p.active_variants:
                if v.stock <= th:
                    items.append((f"{p.name} — {v.color_name}", v.stock))
        elif p.stock <= th:
            items.append((p.name, p.stock))
    items.sort(key=lambda x: x[1])
    return items[:limit] if limit else items


def dashboard_data(days=14):
    today = timezone.localdate()
    start = timezone.make_aware(datetime.combine(today - timedelta(days=days - 1), time.min))
    per_day = {today - timedelta(days=i): 0 for i in range(days)}
    for o in sales_qs().filter(created_at__gte=start).only("created_at", "total"):
        d = timezone.localtime(o.created_at).date()
        if d in per_day:
            per_day[d] += o.total
    today_sales = per_day.get(today, 0)
    return {
        "today_sales": today_sales,
        "total_orders": Order.objects.count(),
        "new_orders": Order.objects.filter(status=Order.NEW).count(),
        "open_tickets": Ticket.objects.exclude(status=Ticket.CLOSED).count(),
        "low_stock": low_stock(8),
        "low_stock_count": len(low_stock()),
        "total_products": Product.objects.filter(status=Product.ACTIVE).count(),
        "draft_products": Product.objects.filter(status=Product.DRAFT).count(),
        "recent_orders": Order.objects.all()[:8],
        "chart": [{"label": d.strftime("%m/%d"), "value": v} for d, v in sorted(per_day.items())],
    }
