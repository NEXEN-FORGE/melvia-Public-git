from dataclasses import dataclass

from catalog.models import Product, ProductVariant

SESSION_KEY = "cart"
MAX_QTY = 20


@dataclass
class Line:
    key: str
    product: Product
    variant: ProductVariant | None
    qty: int
    available: int

    @property
    def unit_price(self) -> int:
        return self.product.price

    @property
    def total(self) -> int:
        return self.unit_price * self.qty

    @property
    def image(self) -> str:
        return self.variant.display_image if self.variant else self.product.display_image

    @property
    def title(self) -> str:
        return self.product.name

    @property
    def problem(self) -> str:
        if self.available <= 0:
            return "ناموجود شده است"
        if self.qty > self.available:
            return f"فقط {self.available} عدد موجود است"
        return ""


def make_key(product_id: int, variant_id: int | None) -> str:
    return f"{product_id}:{variant_id or 0}"


class Cart:
    def __init__(self, request):
        self.session = request.session
        data = self.session.get(SESSION_KEY)
        self.data: dict[str, int] = data if isinstance(data, dict) else {}

    def _save(self):
        self.session[SESSION_KEY] = self.data
        self.session.modified = True

    def add(self, product: Product, variant: ProductVariant | None, qty: int) -> str | None:
        """Add to cart. Returns a Persian error message or None."""
        if product.status != Product.ACTIVE:
            return "این محصول در دسترس نیست."
        if product.has_variants and variant is None:
            return "لطفاً رنگ محصول را انتخاب کنید."
        if variant is not None and (variant.product_id != product.id or not variant.is_active):
            return "رنگ انتخاب‌شده معتبر نیست."
        if variant is None and product.has_variants:
            return "لطفاً رنگ محصول را انتخاب کنید."
        qty = max(1, int(qty))
        key = make_key(product.id, variant.id if variant else None)
        new_qty = self.data.get(key, 0) + qty
        available = product.available_for(variant)
        if available <= 0:
            return "این محصول ناموجود است."
        if new_qty > min(available, MAX_QTY):
            return f"حداکثر تعداد قابل سفارش برای این کالا {min(available, MAX_QTY)} عدد است."
        self.data[key] = new_qty
        self._save()
        return None

    def set_qty(self, key: str, qty: int) -> str | None:
        if key not in self.data:
            return "این کالا در سبد شما نیست."
        if qty <= 0:
            return self.remove(key)
        line = next((l for l in self.lines(prune=False) if l.key == key), None)
        if line is None:
            self.remove(key)
            return "این کالا دیگر در دسترس نیست."
        if qty > min(line.available, MAX_QTY):
            return f"حداکثر تعداد قابل سفارش {min(line.available, MAX_QTY)} عدد است."
        self.data[key] = qty
        self._save()
        return None

    def remove(self, key: str) -> None:
        if key in self.data:
            del self.data[key]
            self._save()
        return None

    def clear(self):
        self.data = {}
        self._save()

    def lines(self, prune: bool = True) -> list[Line]:
        parsed = {}
        for key, qty in self.data.items():
            try:
                pid, vid = (int(x) for x in key.split(":"))
            except ValueError:
                continue
            parsed[key] = (pid, vid or None, int(qty))
        products = Product.objects.prefetch_related("variants").in_bulk({p for p, _, _ in parsed.values()})
        lines, dead = [], []
        for key, (pid, vid, qty) in parsed.items():
            product = products.get(pid)
            if not product or product.status != Product.ACTIVE:
                dead.append(key)
                continue
            variant = None
            if vid:
                variant = next((v for v in product.variants.all() if v.id == vid), None)
                if variant is None or not variant.is_active:
                    dead.append(key)
                    continue
            lines.append(Line(key, product, variant, qty, product.available_for(variant)))
        if prune and dead:
            for k in dead:
                self.data.pop(k, None)
            self._save()
        return lines

    @property
    def count(self) -> int:
        return sum(self.data.values())

    def subtotal(self, lines=None) -> int:
        return sum(l.total for l in (lines if lines is not None else self.lines()))

    # coupon in session
    @property
    def coupon_code(self) -> str:
        return self.session.get("coupon_code", "")

    def set_coupon(self, code: str):
        self.session["coupon_code"] = code
        self.session.modified = True

    def clear_coupon(self):
        self.session.pop("coupon_code", None)
