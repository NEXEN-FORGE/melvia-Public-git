import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponseRedirect, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_http_methods
from django.views.decorators.csrf import csrf_exempt

from catalog.models import Product, ProductVariant
from core.models import SiteSettings
from core.themes import get_current_seasonal_discount_percent
from core.integrations import get_integrations
from core.sms import send_order_confirmation
from core.ratelimit import client_ip, hit
from core.utils import normalize_phone, safe_back

from .cart import Cart
from .forms import CheckoutForm, TrackForm
from .models import Coupon, Order
from .pricing import compute_quote
from .services import OrderError, create_order, change_status
from .payments import PaymentError, get_online_payment_choices, start_payment, verify_zarinpal, verify_and_settle_snappay


def _ajax(request):
    return request.headers.get("x-requested-with") == "XMLHttpRequest"


def _active_coupon(cart: Cart, subtotal: int):
    """Returns (coupon|None, error|None). Silently drops a coupon that stopped being valid."""
    code = cart.coupon_code
    if not code:
        return None, None
    coupon = Coupon.objects.filter(code=code).first()
    error = "کد تخفیف نامعتبر است." if coupon is None else coupon.usage_error(subtotal)
    if error:
        cart.clear_coupon()
        return None, error
    return coupon, None


@login_required
@require_POST
def add_to_cart(request, pk):
    product = get_object_or_404(Product.objects.prefetch_related("variants"), pk=pk)
    variant = None
    vid = request.POST.get("variant")
    if vid:
        variant = get_object_or_404(ProductVariant, pk=vid, product=product)
    try:
        qty = int(request.POST.get("qty", 1))
    except ValueError:
        qty = 1
    cart = Cart(request)
    error = cart.add(product, variant, qty)
    if _ajax(request):
        status = 400 if error else 200
        return JsonResponse({"ok": not error, "message": error or "به سبد خرید اضافه شد.", "count": cart.count}, status=status)
    if error:
        messages.error(request, error)
    else:
        messages.success(request, "به سبد خرید اضافه شد.")
    return redirect(safe_back(request, "orders:cart"))


def cart_view(request):
    cart = Cart(request)
    lines = cart.lines()
    subtotal = cart.subtotal(lines)
    coupon, coupon_error = _active_coupon(cart, subtotal)
    if coupon_error:
        messages.warning(request, coupon_error)
    occasion_discount_percent = get_current_seasonal_discount_percent()
    quote = compute_quote(subtotal, coupon, occasion_discount_percent=occasion_discount_percent)
    blocked = any(l.problem for l in lines)
    return render(request, "orders/cart.html", {
        "lines": lines, "quote": quote, "coupon": coupon, "blocked": blocked, "cfg": SiteSettings.load(),
        "occasion_discount_percent": occasion_discount_percent})


@require_POST
def update_cart(request):
    cart = Cart(request)
    key = request.POST.get("key", "")
    action = request.POST.get("action")
    if action == "remove":
        cart.remove(key)
    else:
        try:
            qty = int(request.POST.get("qty", 1))
        except ValueError:
            qty = 1
        error = cart.set_qty(key, qty)
        if error:
            messages.error(request, error)
    return redirect("orders:cart")


@require_POST
def apply_coupon(request):
    cart = Cart(request)
    if not hit("coupon", client_ip(request), 15, 600):
        messages.error(request, "تلاش‌های زیاد؛ چند دقیقه بعد دوباره امتحان کنید.")
        return redirect("orders:cart")
    if request.POST.get("remove"):
        cart.clear_coupon()
        messages.info(request, "کد تخفیف حذف شد.")
        return redirect("orders:cart")
    code = (request.POST.get("code") or "").strip().upper()
    coupon = Coupon.objects.filter(code=code).first() if code else None
    if coupon is None:
        messages.error(request, "کد تخفیف نامعتبر است.")
    else:
        error = coupon.usage_error(cart.subtotal())
        if error:
            messages.error(request, error)
        else:
            cart.set_coupon(coupon.code)
            messages.success(request, "کد تخفیف اعمال شد.")
    return redirect("orders:cart")


@login_required
def checkout(request):
    cart = Cart(request)
    lines = cart.lines()
    if not lines:
        messages.info(request, "سبد خرید شما خالی است.")
        return redirect("orders:cart")
    if any(l.problem for l in lines):
        messages.error(request, "موجودی بعضی کالاها تغییر کرده است؛ سبد را اصلاح کنید.")
        return redirect("orders:cart")
    subtotal = cart.subtotal(lines)
    coupon, coupon_error = _active_coupon(cart, subtotal)
    occasion_discount_percent = get_current_seasonal_discount_percent()
    quote = compute_quote(subtotal, coupon, occasion_discount_percent=occasion_discount_percent)
    initial = {}
    if request.user.is_authenticated:
        initial = {"full_name": request.user.get_full_name(), "phone": request.user.username}
    payment_choices, snappay_offer = get_online_payment_choices(quote.total)
    form = CheckoutForm(request.POST or None, initial=initial, payment_choices=payment_choices)
    if request.method == "POST" and form.is_valid():
        items = [{"product_id": l.product.id, "variant_id": l.variant.id if l.variant else None, "qty": l.qty} for l in lines]
        try:
            order = create_order(items=items, customer=form.cleaned_data, user=request.user, coupon_code=coupon.code if coupon else "")
        except OrderError as exc:
            messages.error(request, str(exc))
        else:
            if order.payment_method in (Order.ZARINPAL, Order.SNAPPAY):
                try:
                    payment_url = start_payment(order, request)
                except PaymentError as exc:
                    try:
                        change_status(order.pk, Order.CANCELLED, None, "شروع پرداخت آنلاین ناموفق بود")
                    except OrderError:
                        pass
                    messages.error(request, str(exc) + " سبد خرید شما پاک نشده است.")
                    return redirect("orders:cart")
                cart.clear()
                cart.clear_coupon()
                request.session["last_order"] = order.tracking_code
                return HttpResponseRedirect(payment_url)
            cart.clear()
            cart.clear_coupon()
            request.session["last_order"] = order.tracking_code
            cfg = get_integrations()
            if cfg.sms_enabled and cfg.sms_order_notifications:
                send_order_confirmation(order)  # failure never blocks order placement
            return redirect("orders:success", code=order.tracking_code)
    return render(request, "orders/checkout.html", {
        "form": form, "lines": lines, "quote": quote, "coupon": coupon, "snappay_offer": snappay_offer,
        "occasion_discount_percent": occasion_discount_percent,
    })


def success(request, code):
    order = get_object_or_404(Order, tracking_code=code)
    owner = request.user.is_authenticated and order.user_id == request.user.id
    if not owner and request.session.get("last_order") != code:
        return redirect("orders:track")
    return render(request, "orders/success.html", {"order": order, "cfg": SiteSettings.load()})


def track(request):
    form = TrackForm(request.POST or None)
    order = None
    if request.method == "POST":
        if not hit("track", client_ip(request), 10, 600):
            messages.error(request, "تعداد تلاش‌ها زیاد بود؛ چند دقیقه بعد دوباره امتحان کنید.")
        elif form.is_valid():
            code = form.cleaned_data["code"].strip().upper()
            phone = normalize_phone(form.cleaned_data["phone"])
            order = Order.objects.filter(tracking_code=code, phone=phone).prefetch_related("items", "history").first()
            if order is None:
                messages.error(request, "سفارشی با این مشخصات پیدا نشد.")
    return render(request, "orders/track.html", {"form": form, "order": order})


@require_http_methods(["GET"])
def zarinpal_callback(request):
    authority = request.GET.get("Authority", "")
    status = request.GET.get("Status", "")
    if not authority:
        messages.error(request, "شناسه پرداخت ارسال نشده است.")
        return redirect("orders:track")
    order = Order.objects.filter(gateway_authority=authority, payment_method=Order.ZARINPAL).first()
    if not order:
        messages.error(request, "سفارش مربوط به این پرداخت پیدا نشد.")
        return redirect("orders:track")
    already_paid = order.is_paid
    ok, detail = (verify_zarinpal(order, authority) if status.upper() == "OK" else (False, "پرداخت توسط کاربر لغو یا ناموفق شد."))
    request.session["last_order"] = order.tracking_code
    if ok:
        messages.success(request, "پرداخت با موفقیت تأیید شد.")
        if not already_paid:
            cfg = get_integrations()
            if cfg.sms_enabled and cfg.sms_order_notifications:
                send_order_confirmation(order)
    else:
        messages.error(request, detail)
    return redirect("orders:success", code=order.tracking_code)


@csrf_exempt
@require_POST
def snappay_callback(request):
    callback_data = request.POST
    if request.content_type == "application/json":
        try:
            callback_data = json.loads(request.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return HttpResponse("بدنهٔ Callback اسنپ‌پی معتبر نیست.", status=400)
    transaction_id = str(callback_data.get("transactionId", ""))
    state = str(callback_data.get("state", ""))
    raw_amount = callback_data.get("amount", "0")
    try:
        amount = int(raw_amount)
    except (TypeError, ValueError):
        amount = -1
    order = Order.objects.filter(gateway_transaction_id=transaction_id, payment_method=Order.SNAPPAY).first()
    if not order:
        return HttpResponse("تراکنش شناخته نشد.", status=400)
    already_paid = order.is_paid and order.gateway_settled
    try:
        ok, detail = verify_and_settle_snappay(order, transaction_id, amount, state)
    except PaymentError as exc:
        ok, detail = False, str(exc)
    request.session["last_order"] = order.tracking_code
    if ok:
        if not already_paid:
            cfg = get_integrations()
            if cfg.sms_enabled and cfg.sms_order_notifications:
                send_order_confirmation(order)
        messages.success(request, "پرداخت اعتباری اسنپ‌پی تأیید و تسویه شد.")
        return redirect("orders:success", code=order.tracking_code)
    messages.error(request, detail)
    return redirect("orders:success", code=order.tracking_code)
