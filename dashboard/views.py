import csv
import json
import os
from pathlib import Path
from datetime import datetime, time, timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from catalog.models import Product, ProductVariant, Review, StockMovement
from core.models import IntegrationSettings, NewsletterSubscriber, SiteAppearance, SiteSettings
from core.shipping import ShippingAPIError, send_order as send_shipping_order
from core.themes import THEMES
from core.integrations import get_integrations
from orders.models import Order, OrderItem
from orders.services import OrderError, change_status, create_pos_sale
from support.models import Ticket, TicketMessage
from wheel.models import Spin

from . import stats
from .decorators import staff_required, superuser_required
from .forms import (GeneralSettingsForm, IntegrationSettingsForm, PopupSettingsForm,
                    SeasonalAppearanceForm, ShippingSettingsForm, StockAdjustForm)

User = get_user_model()


@staff_required
def home(request):
    return render(request, "dashboard/home.html", {**stats.dashboard_data(), "nav": "home"})


# ---------------------------------------------------------------- orders
@staff_required
def order_list(request):
    qs = Order.objects.all()
    status = request.GET.get("status", "")
    channel = request.GET.get("channel", "")
    q = (request.GET.get("q") or "").strip()
    if status:
        qs = qs.filter(status=status)
    if channel:
        qs = qs.filter(channel=channel)
    if q:
        qs = qs.filter(Q(tracking_code__icontains=q) | Q(phone__icontains=q) | Q(full_name__icontains=q))
    from django.core.paginator import Paginator
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    return render(request, "dashboard/order_list.html", {
        "page": page, "status": status, "channel": channel, "q": q, "statuses": Order.STATUSES, "nav": "orders"})


@staff_required
def order_detail(request, pk):
    order = get_object_or_404(Order.objects.prefetch_related("items", "history"), pk=pk)
    return render(request, "dashboard/order_detail.html", {
        "order": order, "statuses": Order.STATUSES, "nav": "orders",
        "requires_gateway_refund_confirmation": order.is_paid and order.payment_method in (Order.ZARINPAL, Order.SNAPPAY),
    })


@staff_required
@require_POST
def order_action(request, pk):
    order = get_object_or_404(Order, pk=pk)
    action = request.POST.get("action")
    if action == "status":
        try:
            change_status(
                order.pk, request.POST.get("status", ""), request.user,
                request.POST.get("note", "")[:200],
                gateway_refund_confirmed=request.POST.get("gateway_refund_confirmed") == "1",
            )
            messages.success(request, "وضعیت سفارش تغییر کرد.")
        except OrderError as exc:
            messages.error(request, str(exc))
    elif action == "paid":
        if order.payment_method in (Order.ZARINPAL, Order.SNAPPAY):
            messages.error(request, "وضعیت پرداخت درگاه فقط پس از تأیید سرور درگاه تغییر می‌کند؛ آن را دستی تغییر نده.")
        else:
            order.is_paid = request.POST.get("is_paid") == "1"
            order.save(update_fields=["is_paid", "updated_at"])
            messages.success(request, "وضعیت پرداخت ذخیره شد.")
    elif action == "shipping":
        order.carrier = request.POST.get("carrier", "")[:60]
        order.shipping_tracking_code = request.POST.get("shipping_tracking_code", "")[:60]
        order.save(update_fields=["carrier", "shipping_tracking_code", "updated_at"])
        messages.success(request, "اطلاعات ارسال ذخیره شد.")
    elif action == "shipping_api":
        try:
            tracking = send_shipping_order(order)
            cfg = get_integrations()
            order.carrier = cfg.shipping_carrier_name[:60]
            order.shipping_tracking_code = tracking
            order.save(update_fields=["carrier", "shipping_tracking_code", "updated_at"])
            messages.success(request, f"مرسوله ثبت شد. کد رهگیری: {tracking}")
        except ShippingAPIError as exc:
            messages.error(request, str(exc))
    return redirect("dashboard:order_detail", pk=pk)


# ---------------------------------------------------------------- inventory
@staff_required
def inventory(request):
    if request.method == "POST":
        form = StockAdjustForm(request.POST)
        if form.is_valid():
            kind, _, raw_id = form.cleaned_data["target"].partition(":")
            delta = form.cleaned_data["delta"]
            try:
                with transaction.atomic():
                    if kind == "v":
                        variant = ProductVariant.objects.select_for_update().select_related("product").get(pk=int(raw_id))
                        product, target = variant.product, variant
                    else:
                        product = Product.objects.select_for_update().get(pk=int(raw_id))
                        variant, target = None, product
                    if target.stock + delta < 0:
                        raise OrderError("موجودی نمی‌تواند منفی شود.")
                    type(target).objects.filter(pk=target.pk).update(stock=F("stock") + delta)
                    # Inventory edits are product edits too; keep the storefront's relative timestamp current.
                    Product.objects.filter(pk=product.pk).update(updated_at=timezone.now())
                    StockMovement.objects.create(
                        product=product, variant=variant, delta=delta, reason=StockMovement.MANUAL,
                        note=form.cleaned_data["note"], created_by=request.user)
                messages.success(request, "موجودی اصلاح شد.")
            except OrderError as exc:
                messages.error(request, str(exc))
            except (ValueError, Product.DoesNotExist, ProductVariant.DoesNotExist):
                messages.error(request, "کالا پیدا نشد.")
        else:
            messages.error(request, "مقدار واردشده معتبر نیست.")
        return redirect("dashboard:inventory")
    rows = []
    for p in Product.objects.select_related("category").prefetch_related("variants"):
        if p.variants.exists():
            for v in p.variants.all():
                rows.append({"target": f"v:{v.id}", "name": f"{p.name} — {v.color_name}", "sku": p.sku, "stock": v.stock})
        else:
            rows.append({"target": f"p:{p.id}", "name": p.name, "sku": p.sku, "stock": p.stock})
    th = SiteSettings.load().low_stock_threshold
    movements = StockMovement.objects.select_related("product", "variant")[:30]
    return render(request, "dashboard/inventory.html", {"rows": rows, "threshold": th, "movements": movements, "nav": "inventory"})


# ---------------------------------------------------------------- tickets
@staff_required
def ticket_list(request):
    status = request.GET.get("status", "")
    qs = Ticket.objects.all()
    if status:
        qs = qs.filter(status=status)
    return render(request, "dashboard/ticket_list.html", {"tickets": qs[:200], "status": status, "statuses": Ticket.STATUSES, "nav": "tickets"})


@staff_required
def ticket_detail(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "reply":
            body = (request.POST.get("body") or "").strip()[:3000]
            if body and ticket.is_open:
                TicketMessage.objects.create(ticket=ticket, author_type=TicketMessage.STAFF, author=request.user, body=body)
                ticket.status = Ticket.ANSWERED
                ticket.save(update_fields=["status", "updated_at"])
                messages.success(request, "پاسخ ثبت شد.")
            else:
                messages.error(request, "متن پاسخ خالی است یا تیکت بسته است.")
        elif action == "status":
            new = request.POST.get("status")
            if new in dict(Ticket.STATUSES):
                ticket.status = new
                ticket.save(update_fields=["status", "updated_at"])
                messages.success(request, "وضعیت تیکت تغییر کرد.")
        return redirect("dashboard:ticket_detail", pk=pk)
    return render(request, "dashboard/ticket_detail.html", {"ticket": ticket, "statuses": Ticket.STATUSES, "nav": "tickets"})


# ---------------------------------------------------------------- reviews / newsletter / customers / wheel spins
@staff_required
def review_list(request):
    if request.method == "POST":
        review = get_object_or_404(Review, pk=request.POST.get("id"))
        if request.POST.get("action") == "approve":
            review.is_approved = True
            review.save(update_fields=["is_approved"])
            messages.success(request, "نظر منتشر شد.")
        elif request.POST.get("action") == "reject":
            review.delete()
            messages.success(request, "نظر حذف شد.")
        return redirect("dashboard:review_list")
    reviews = Review.objects.select_related("product", "user").order_by("is_approved", "-created_at")[:200]
    return render(request, "dashboard/review_list.html", {"reviews": reviews, "nav": "reviews"})


@staff_required
def newsletter_list(request):
    if request.method == "POST":
        NewsletterSubscriber.objects.filter(pk=request.POST.get("id")).delete()
        messages.success(request, "مشترک حذف شد.")
        return redirect("dashboard:newsletter_list")
    subs = NewsletterSubscriber.objects.all()[:500]
    return render(request, "dashboard/newsletter_list.html", {"subs": subs, "total": NewsletterSubscriber.objects.count(), "nav": "newsletter"})


@staff_required
def newsletter_export(request):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="newsletter.csv"'
    response.write("\ufeff")
    w = csv.writer(response)
    w.writerow(["email", "created_at"])
    for s in NewsletterSubscriber.objects.all():
        w.writerow([s.email, s.created_at.isoformat()])
    return response


@staff_required
def customer_list(request):
    customers = (User.objects.filter(is_staff=False)
                 .annotate(order_count=Count("orders"), spent=Sum("orders__total", filter=~Q(orders__status="cancelled")))
                 .order_by("-date_joined")[:300])
    return render(request, "dashboard/customer_list.html", {"customers": customers, "nav": "customers"})


@staff_required
def wheel_spins(request):
    return render(request, "dashboard/wheel_spins.html", {"spins": Spin.objects.select_related("prize", "coupon")[:200], "nav": "spins"})


# ---------------------------------------------------------------- reports
def _parse_date(value, default):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return default


@staff_required
def reports(request):
    today = timezone.localdate()
    end = _parse_date(request.GET.get("to"), today)
    start = _parse_date(request.GET.get("from"), end - timedelta(days=29))
    lo = timezone.make_aware(datetime.combine(start, time.min))
    hi = timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min))
    orders = stats.sales_qs().filter(created_at__gte=lo, created_at__lt=hi)
    agg = orders.aggregate(revenue=Sum("total"), count=Count("id"), discounts=Sum("discount"))
    paid = orders.filter(is_paid=True).aggregate(s=Sum("total"))["s"] or 0
    by_channel = orders.values("channel").annotate(n=Count("id"), s=Sum("total"))
    top = (OrderItem.objects.filter(order__in=orders).values("name")
           .annotate(qty=Sum("quantity"), revenue=Sum(F("unit_price") * F("quantity"))).order_by("-qty")[:10])
    daily = {}
    for o in orders.only("created_at", "total"):
        d = timezone.localtime(o.created_at).date()
        daily.setdefault(d, [0, 0])
        daily[d][0] += 1
        daily[d][1] += o.total
    daily_rows = sorted(daily.items())
    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="sales_{start}_{end}.csv"'
        response.write("\ufeff")
        w = csv.writer(response)
        w.writerow(["tracking_code", "date", "channel", "status", "subtotal", "discount", "shipping", "total", "paid"])
        for o in orders:
            w.writerow([o.tracking_code, timezone.localtime(o.created_at).strftime("%Y-%m-%d %H:%M"), o.channel, o.status,
                        o.subtotal, o.discount, o.shipping_fee, o.total, int(o.is_paid)])
        return response
    return render(request, "dashboard/reports.html", {
        "start": start, "end": end, "agg": agg, "paid": paid, "by_channel": by_channel, "top": top,
        "daily_rows": daily_rows, "nav": "reports"})


# ---------------------------------------------------------------- settings
SETTINGS_SECTIONS = {
    "shipping": ("ارسال و موجودی", ShippingSettingsForm),
    "popup": ("پاپ‌آپ", PopupSettingsForm),
    "general": ("اطلاعات تماس و عمومی", GeneralSettingsForm),
}


@superuser_required
def settings_view(request, section):
    if section not in SETTINGS_SECTIONS:
        return redirect("dashboard:settings", section="shipping")
    title, form_class = SETTINGS_SECTIONS[section]
    cfg = SiteSettings.load()
    form = form_class(request.POST or None, instance=cfg)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تنظیمات ذخیره شد.")
        return redirect("dashboard:settings", section=section)
    return render(request, "dashboard/settings.html", {
        "form": form, "section": section, "title": title, "sections": SETTINGS_SECTIONS, "nav": f"settings-{section}"})


@superuser_required
@require_POST
def test_mediana_connection_view(request):
    from core.sms import test_mediana_connection
    ok, detail = test_mediana_connection()
    if ok:
        messages.success(request, detail)
    else:
        messages.error(request, detail)
    return redirect("dashboard:integrations")


@superuser_required
@require_GET
def backup_latest_download(request):
    """Download the newest private backup; never expose it to ordinary staff."""
    base_dir = Path(settings.BASE_DIR).resolve()
    backup_dir = Path(os.environ.get("MELVIA_BACKUP_DIR", str(base_dir / "database" / "backups"))).expanduser().resolve()
    if not backup_dir.exists() or not backup_dir.is_dir():
        raise Http404("هنوز نسخه پشتیبانی ساخته نشده است.")
    candidates = [p for p in backup_dir.glob("melvia-full-backup_*.zip") if p.is_file()]
    if not candidates:
        raise Http404("هنوز نسخه پشتیبانی ساخته نشده است.")
    latest = max(candidates, key=lambda p: p.stat().st_mtime)
    response = FileResponse(latest.open("rb"), as_attachment=True, filename=latest.name, content_type="application/zip")
    response["Cache-Control"] = "private, no-store, max-age=0"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@superuser_required
def integrations_view(request):
    integration_cfg = IntegrationSettings.load()
    site_cfg = SiteSettings.load()
    form = IntegrationSettingsForm(
        request.POST or None,
        instance=integration_cfg,
        site_settings=site_cfg,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تنظیمات اتصال‌ها ذخیره شد. کلیدها به‌صورت رمزگذاری‌شده نگهداری می‌شوند.")
        return redirect("dashboard:integrations")
    return render(request, "dashboard/integrations.html", {
        "form": form, "nav": "settings-integrations",
    })


@superuser_required
def appearance_view(request):
    appearance = SiteAppearance.load()
    form = SeasonalAppearanceForm(request.POST or None, instance=appearance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "ظاهر مناسبتی سایت ذخیره شد.")
        return redirect("dashboard:appearance")
    previews = [{"key": key, **value} for key, value in THEMES.items()]
    return render(request, "dashboard/appearance.html", {
        "form": form, "previews": previews, "active_mode": appearance.active_mode, "nav": "appearance",
    })


# ---------------------------------------------------------------- POS
@staff_required
def pos(request):
    if request.method == "POST":
        try:
            raw = json.loads(request.POST.get("items_json", "[]"))
            items = [{"product_id": int(i["product"]), "variant_id": int(i["variant"]) if i.get("variant") else None,
                      "qty": int(i["qty"])} for i in raw]
        except (ValueError, KeyError, TypeError):
            messages.error(request, "داده‌های فروش نامعتبر است.")
            return redirect("dashboard:pos")
        try:
            order = create_pos_sale(
                items=items, user=request.user, payment_method=request.POST.get("payment_method", ""),
                full_name=request.POST.get("full_name", "")[:120], phone=request.POST.get("phone", "")[:20],
                note=request.POST.get("note", "")[:300])
        except OrderError as exc:
            messages.error(request, str(exc))
            return redirect("dashboard:pos")
        messages.success(request, f"فروش ثبت شد: {order.tracking_code}")
        return redirect("dashboard:receipt", pk=order.pk)
    products = []
    for p in Product.objects.filter(status=Product.ACTIVE).prefetch_related("variants").select_related("category"):
        products.append({
            "id": p.id, "name": p.name, "sku": p.sku, "price": p.price, "stock": p.stock,
            "variants": [{"id": v.id, "name": v.color_name, "stock": v.stock} for v in p.active_variants],
        })
    return render(request, "dashboard/pos.html", {"products": products, "methods": [(Order.POS_CASH, "نقدی"), (Order.POS_CARD, "کارتخوان")], "nav": "pos"})


@staff_required
def receipt(request, pk):
    order = get_object_or_404(Order.objects.prefetch_related("items"), pk=pk)
    return render(request, "dashboard/receipt.html", {"order": order})
