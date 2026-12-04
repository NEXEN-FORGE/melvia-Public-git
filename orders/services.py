"""Transaction-safe order, stock and status logic. Views must go through these functions."""
from django.db import transaction
from django.db.models import F

from catalog.models import Product, ProductVariant, StockMovement
from core.models import SiteSettings
from core.utils import normalize_phone

from .models import Coupon, Order, OrderItem, OrderStatusHistory
from .pricing import compute_quote


class OrderError(Exception):
    """User-presentable (Persian) error."""


def _lock_targets(items):
    pids = {i["product_id"] for i in items}
    vids = {i["variant_id"] for i in items if i.get("variant_id")}
    products = Product.objects.select_for_update().in_bulk(pids)
    variants = ProductVariant.objects.select_for_update().in_bulk(vids)
    return products, variants


def _resolve(items, require_active=True):
    """Validate items against locked rows. items: [{'product_id','variant_id','qty'}]"""
    products, variants = _lock_targets(items)
    resolved = []
    for it in items:
        product = products.get(it["product_id"])
        if not product or (require_active and product.status != Product.ACTIVE):
            raise OrderError("یکی از محصولات سبد دیگر در دسترس نیست.")
        variant = None
        if it.get("variant_id"):
            variant = variants.get(it["variant_id"])
            if not variant or variant.product_id != product.id or not variant.is_active:
                raise OrderError(f"رنگ انتخاب‌شده برای «{product.name}» معتبر نیست.")
        elif ProductVariant.objects.filter(product=product, is_active=True).exists():
            raise OrderError(f"برای «{product.name}» باید رنگ انتخاب شود.")
        qty = int(it["qty"])
        if qty < 1:
            raise OrderError("تعداد نامعتبر است.")
        available = variant.stock if variant else product.stock
        if qty > available:
            raise OrderError(f"موجودی «{product.name}» کافی نیست (موجود: {available}).")
        resolved.append((product, variant, qty))
    # same product+variant twice in one order must also fit in stock
    totals = {}
    for product, variant, qty in resolved:
        k = (product.id, variant.id if variant else 0)
        totals[k] = totals.get(k, 0) + qty
        available = variant.stock if variant else product.stock
        if totals[k] > available:
            raise OrderError(f"موجودی «{product.name}» کافی نیست.")
    return resolved


def deduct_stock(order: Order, reason: str, user=None):
    """Lock rows, verify, decrement and log. Must run inside transaction.atomic()."""
    if order.stock_deducted:
        return
    items = list(order.items.select_related("product", "variant"))
    products = Product.objects.select_for_update().in_bulk({i.product_id for i in items})
    variants = ProductVariant.objects.select_for_update().in_bulk({i.variant_id for i in items if i.variant_id})
    for it in items:
        target = variants[it.variant_id] if it.variant_id else products[it.product_id]
        if target.stock < it.quantity:
            raise OrderError(f"موجودی «{it.name}» برای کسر از انبار کافی نیست.")
    for it in items:
        model = ProductVariant if it.variant_id else Product
        model.objects.filter(pk=it.variant_id or it.product_id).update(stock=F("stock") - it.quantity)
        StockMovement.objects.create(
            product=it.product, variant=it.variant, delta=-it.quantity, reason=reason,
            reference=order.tracking_code, created_by=user)
    order.stock_deducted = True
    order.save(update_fields=["stock_deducted", "updated_at"])


def restore_stock(order: Order, user=None):
    if not order.stock_deducted:
        return
    for it in order.items.select_related("product", "variant"):
        model = ProductVariant if it.variant_id else Product
        model.objects.filter(pk=it.variant_id or it.product_id).update(stock=F("stock") + it.quantity)
        StockMovement.objects.create(
            product=it.product, variant=it.variant, delta=it.quantity, reason=StockMovement.ORDER_CANCEL,
            reference=order.tracking_code, created_by=user)
    order.stock_deducted = False
    order.save(update_fields=["stock_deducted", "updated_at"])


@transaction.atomic
def create_order(*, items, customer: dict, user=None, coupon_code: str = "") -> Order:
    """Create an online order. `customer` holds validated form data."""
    if not items:
        raise OrderError("سبد خرید خالی است.")
    cfg = SiteSettings.load()
    resolved = _resolve(items)
    subtotal = sum(p.price * q for p, _, q in resolved)
    phone = normalize_phone(customer["phone"])

    coupon = None
    if coupon_code:
        coupon = Coupon.objects.select_for_update().filter(code=coupon_code.strip().upper()).first()
        if coupon is None:
            raise OrderError("کد تخفیف نامعتبر است.")
        error = coupon.usage_error(subtotal, phone)
        if error:
            raise OrderError(error)
    quote = compute_quote(subtotal, coupon, cfg)

    order = Order.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        channel="online", payment_method=customer["payment_method"],
        full_name=customer["full_name"], phone=phone, province=customer.get("province", ""),
        city=customer.get("city", ""), address=customer.get("address", ""),
        postal_code=customer.get("postal_code", ""), note=customer.get("note", ""),
        subtotal=quote.subtotal, discount=quote.discount, occasion_discount=quote.seasonal_discount,
        shipping_fee=quote.shipping_fee, total=quote.total,
        coupon=coupon, coupon_code=coupon.code if coupon else "",
    )
    for product, variant, qty in resolved:
        OrderItem.objects.create(
            order=order, product=product, variant=variant, name=product.name,
            color_name=variant.color_name if variant else "", unit_price=product.price, quantity=qty)
    if coupon:
        Coupon.objects.filter(pk=coupon.pk).update(used_count=F("used_count") + 1)
    OrderStatusHistory.objects.create(order=order, status=Order.NEW, note="سفارش ثبت شد", created_by=user if getattr(user, "is_authenticated", False) else None)
    if cfg.inventory_policy == "placed":
        deduct_stock(order, StockMovement.ORDER)
    return order


@transaction.atomic
def change_status(order_id: int, new_status: str, user=None, note: str = "", *, gateway_refund_confirmed: bool = False) -> Order:
    order = Order.objects.select_for_update().get(pk=order_id)
    if new_status not in order.allowed_next:
        raise OrderError("این تغییر وضعیت مجاز نیست.")
    cfg = SiteSettings.load()
    if new_status == Order.CANCELLED:
        if (order.is_paid and order.payment_method in (Order.ZARINPAL, Order.SNAPPAY)
                and not gateway_refund_confirmed):
            raise OrderError("این سفارش از درگاه آنلاین پرداخت شده است. ابتدا لغو/استرداد را در پنل همان درگاه انجام بده و سپس تأیید آن را علامت بزن.")
        restore_stock(order, user)
    elif cfg.inventory_policy == "confirmed" and not order.stock_deducted and order.channel == "online":
        deduct_stock(order, StockMovement.ORDER, user)
    order.status = new_status
    order.save(update_fields=["status", "updated_at"])
    OrderStatusHistory.objects.create(order=order, status=new_status, note=note, created_by=user)
    return order


@transaction.atomic
def create_pos_sale(*, items, user, payment_method: str, full_name: str = "", phone: str = "", note: str = "") -> Order:
    """Physical sale: stock is decremented immediately and a StockMovement(reason=pos) is written."""
    if not items:
        raise OrderError("هیچ کالایی انتخاب نشده است.")
    if payment_method not in (Order.POS_CASH, Order.POS_CARD):
        raise OrderError("روش پرداخت نامعتبر است.")
    resolved = _resolve(items)
    subtotal = sum(p.price * q for p, _, q in resolved)
    order = Order.objects.create(
        user=None, channel="pos", status=Order.DELIVERED, payment_method=payment_method, is_paid=True,
        full_name=full_name, phone=normalize_phone(phone) if phone else "", note=note,
        subtotal=subtotal, discount=0, shipping_fee=0, total=subtotal)
    for product, variant, qty in resolved:
        OrderItem.objects.create(
            order=order, product=product, variant=variant, name=product.name,
            color_name=variant.color_name if variant else "", unit_price=product.price, quantity=qty)
    OrderStatusHistory.objects.create(order=order, status=Order.DELIVERED, note=f"فروش حضوری توسط {user}", created_by=user)
    deduct_stock(order, StockMovement.POS, user)
    return order
