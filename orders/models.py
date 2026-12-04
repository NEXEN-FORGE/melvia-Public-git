from django.conf import settings
from django.db import models
from django.utils import timezone

from catalog.models import Product, ProductVariant
from core.utils import normalize_phone, unique_code


class Coupon(models.Model):
    PERCENT, FIXED, FREE_SHIPPING = "percent", "fixed", "free_shipping"
    TYPES = [(PERCENT, "درصدی"), (FIXED, "مبلغ ثابت"), (FREE_SHIPPING, "ارسال رایگان")]
    ADMIN, WHEEL = "admin", "wheel"

    code = models.CharField("کد", max_length=30, unique=True)
    type = models.CharField("نوع", max_length=14, choices=TYPES)
    value = models.DecimalField("مقدار", max_digits=10, decimal_places=2, default=0, help_text="درصد (مثلاً ۲٫۲۵) یا تومان؛ برای ارسال رایگان نادیده گرفته می‌شود")
    max_discount = models.PositiveIntegerField("سقف تخفیف درصدی (تومان)", null=True, blank=True)
    min_order = models.PositiveIntegerField("حداقل مبلغ سفارش (تومان)", default=0)
    max_uses = models.PositiveIntegerField("حداکثر دفعات استفاده", null=True, blank=True, help_text="خالی = نامحدود")
    used_count = models.PositiveIntegerField("دفعات استفاده‌شده", default=0, editable=False)
    expires_at = models.DateTimeField("انقضا", null=True, blank=True)
    is_active = models.BooleanField("فعال", default=True)
    source = models.CharField("منبع", max_length=6, default=ADMIN, editable=False)
    restricted_phone = models.CharField("محدود به شماره", max_length=11, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "کد تخفیف"
        verbose_name_plural = "کدهای تخفیف"

    def __str__(self):
        return self.code

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def usage_error(self, subtotal: int, phone: str | None = None) -> str | None:
        """Return an error message in Persian, or None if the coupon can be applied."""
        if not self.is_active:
            return "این کد تخفیف فعال نیست."
        if self.expires_at and self.expires_at < timezone.now():
            return "مهلت استفاده از این کد تخفیف تمام شده است."
        if self.max_uses is not None and self.used_count >= self.max_uses:
            return "ظرفیت استفاده از این کد تخفیف تمام شده است."
        if subtotal < self.min_order:
            from core.templatetags.melvia import number
            return f"حداقل مبلغ سفارش برای این کد {number(self.min_order)} تومان است."
        if self.restricted_phone and phone is not None and normalize_phone(phone) != self.restricted_phone:
            return "این کد تخفیف برای شماره تماس دیگری صادر شده است."
        return None


class Order(models.Model):
    NEW, CONFIRMED, PROCESSING, SHIPPED, DELIVERED, CANCELLED = (
        "new", "confirmed", "processing", "shipped", "delivered", "cancelled")
    STATUSES = [
        (NEW, "جدید"), (CONFIRMED, "تأیید شده"), (PROCESSING, "در حال آماده‌سازی"),
        (SHIPPED, "ارسال شده"), (DELIVERED, "تحویل شده"), (CANCELLED, "لغو شده"),
    ]
    TRANSITIONS = {
        NEW: [CONFIRMED, CANCELLED],
        CONFIRMED: [PROCESSING, SHIPPED, CANCELLED],
        PROCESSING: [SHIPPED, CANCELLED],
        SHIPPED: [DELIVERED, CANCELLED],
        DELIVERED: [],
        CANCELLED: [],
    }
    COD, CARD, POS_CASH, POS_CARD = "cod", "card_to_card", "pos_cash", "pos_card"
    ZARINPAL, SNAPPAY = "zarinpal", "snappay"
    PAYMENT_METHODS = [
        (COD, "پرداخت در محل"), (CARD, "کارت‌به‌کارت"),
        (ZARINPAL, "زرین‌پال"), (SNAPPAY, "اسنپ‌پی"),
        (POS_CASH, "نقدی (حضوری)"), (POS_CARD, "کارتخوان (حضوری)"),
    ]
    ONLINE_PAYMENT_METHODS = [(COD, "پرداخت در محل"), (CARD, "کارت‌به‌کارت (تأیید دستی)"),
                              (ZARINPAL, "پرداخت آنلاین زرین‌پال"), (SNAPPAY, "پرداخت اعتباری اسنپ‌پی")]
    CHANNELS = [("online", "آنلاین"), ("pos", "حضوری")]

    tracking_code = models.CharField("کد رهگیری", max_length=14, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    channel = models.CharField("کانال", max_length=6, choices=CHANNELS, default="online")
    status = models.CharField("وضعیت", max_length=12, choices=STATUSES, default=NEW)

    full_name = models.CharField("نام و نام خانوادگی", max_length=120, blank=True)
    phone = models.CharField("شماره تماس", max_length=11, blank=True, db_index=True)
    province = models.CharField("استان", max_length=60, blank=True)
    city = models.CharField("شهر", max_length=60, blank=True)
    address = models.TextField("نشانی", blank=True)
    postal_code = models.CharField("کد پستی", max_length=10, blank=True)
    note = models.TextField("توضیحات مشتری", blank=True)

    payment_method = models.CharField("روش پرداخت", max_length=14, choices=PAYMENT_METHODS, default=COD)
    is_paid = models.BooleanField("پرداخت تأیید شده", default=False)
    gateway_authority = models.CharField("شناسه پرداخت درگاه", max_length=100, blank=True, db_index=True)
    gateway_transaction_id = models.CharField("شناسه تراکنش اسنپ‌پی", max_length=80, blank=True, unique=True, null=True)
    gateway_payment_token = models.CharField("توکن پرداخت اسنپ‌پی", max_length=200, blank=True, editable=False)
    gateway_reference = models.CharField("شماره مرجع پرداخت", max_length=100, blank=True)
    gateway_verify_attempted = models.BooleanField("درخواست Verify اسنپ‌پی ارسال شده", default=False)
    gateway_verified = models.BooleanField("تراکنش درگاه تأیید شده", default=False)
    gateway_settled = models.BooleanField("تراکنش درگاه تسویه شده", default=False)

    subtotal = models.PositiveIntegerField(default=0)
    discount = models.PositiveIntegerField(default=0)
    occasion_discount = models.PositiveIntegerField("تخفیف مناسبتی", default=0)
    shipping_fee = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(default=0)
    coupon = models.ForeignKey(Coupon, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    coupon_code = models.CharField(max_length=30, blank=True)

    carrier = models.CharField("شرکت حمل", max_length=60, blank=True)
    shipping_tracking_code = models.CharField("کد رهگیری مرسوله (ثبت دستی)", max_length=60, blank=True)
    stock_deducted = models.BooleanField(default=False, editable=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "سفارش"
        verbose_name_plural = "سفارش‌ها"

    def __str__(self):
        return self.tracking_code

    def save(self, *args, **kwargs):
        if not self.tracking_code:
            self.tracking_code = unique_code(Order, "tracking_code", "ML-", 8)
        super().save(*args, **kwargs)

    @property
    def coupon_discount(self):
        return max(0, self.discount - self.occasion_discount)

    @property
    def allowed_next(self):
        return self.TRANSITIONS.get(self.status, [])


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    variant = models.ForeignKey(ProductVariant, null=True, blank=True, on_delete=models.PROTECT)
    name = models.CharField(max_length=160)
    color_name = models.CharField(max_length=50, blank=True)
    unit_price = models.PositiveIntegerField()
    quantity = models.PositiveIntegerField()

    @property
    def line_total(self):
        return self.unit_price * self.quantity

    def __str__(self):
        return f"{self.name} x{self.quantity}"


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="history")
    status = models.CharField(max_length=12, choices=Order.STATUSES)
    note = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
