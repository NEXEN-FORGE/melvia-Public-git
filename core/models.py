from django.core.exceptions import ValidationError
from django.core.cache import cache
from django.db import models
from django.core.validators import MaxValueValidator

from .fields import WebPImageField


def validate_destination(value: str) -> None:
    if value and not (value.startswith("/") or value.startswith("http://") or value.startswith("https://")):
        raise ValidationError("آدرس باید با / یا http(s):// شروع شود.")


class SiteAppearance(models.Model):
    """Singleton controlling seasonal look, automatic calendar mode and campaign banner."""

    AUTO = "auto"
    THEME_CHOICES = [
        (AUTO, "تغییر خودکار بر اساس مناسبت و فصل"),
        ("classic", "ملویا کلاسیک"),
        ("spring", "بهار"),
        ("summer", "تابستان"),
        ("autumn", "پاییز"),
        ("winter", "زمستان"),
        ("nowruz", "نوروز"),
        ("halloween", "هالووین"),
        ("black_friday", "بلک‌فرایدی"),
        ("yalda", "شب یلدا"),
        ("chaharshanbe_suri", "چهارشنبه‌سوری"),
    ]

    active_mode = models.CharField(
        "حالت فعال سایت", max_length=20, choices=THEME_CHOICES, default=AUTO,
        help_text="در حالت خودکار، سایت با توجه به تاریخ ایران حال‌وهوای فصل یا مناسبت را انتخاب می‌کند.",
    )
    campaign_enabled = models.BooleanField("بنر مناسبتی بالای صفحه اصلی نمایش داده شود", default=True)
    seasonal_effects_enabled = models.BooleanField(
        "افکت‌های متحرک فصل‌ها فعال باشد", default=True,
        help_text="در هر بار بازدید، ۱۰ افکت سبک متناسب با فصل یا مناسبت؛ با رعایت تنظیم کاهش حرکت مرورگر."
    )
    seasonal_discount_percent = models.PositiveSmallIntegerField(
        "تخفیف سراسری مناسبت (درصد)", default=2,
        validators=[MaxValueValidator(50)],
        help_text="این تخفیف روی همه محصولاتِ حالت‌های مناسبتی اعمال می‌شود؛ برای خاموش‌کردن مقدار ۰ را وارد کن. در حالت کلاسیک تخفیف مناسبتی اعمال نمی‌شود."
    )
    campaign_title = models.CharField("عنوان دلخواه بنر (اختیاری)", max_length=120, blank=True)
    campaign_subtitle = models.CharField("متن دلخواه بنر (اختیاری)", max_length=240, blank=True)
    campaign_button_text = models.CharField("متن دکمه بنر", max_length=40, blank=True)
    campaign_destination = models.CharField(
        "لینک دکمه بنر", max_length=300, blank=True, validators=[validate_destination]
    )

    class Meta:
        verbose_name = "ظاهر مناسبتی سایت"
        verbose_name_plural = "ظاهر مناسبتی سایت"

    def __str__(self):
        return "ظاهر مناسبتی سایت"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete("melvia:site-appearance:v1")

    @classmethod
    def load(cls):
        key = "melvia:site-appearance:v1"
        obj = cache.get(key)
        if obj is None:
            obj, _ = cls.objects.get_or_create(pk=1)
            cache.set(key, obj, 180)
        return obj


class SiteSettings(models.Model):
    """Singleton with every admin-configurable store setting."""

    INVENTORY_POLICIES = [
        ("placed", "کسر موجودی هنگام ثبت سفارش"),
        ("confirmed", "کسر موجودی هنگام تأیید سفارش توسط مدیر"),
    ]

    # shipping & inventory
    shipping_fee = models.PositiveIntegerField("هزینه ارسال استاندارد (تومان)", default=40000)
    free_shipping_threshold = models.PositiveIntegerField(
        "حداقل خرید برای ارسال رایگان (تومان)", default=2000000, help_text="۰ = ارسال رایگان غیرفعال")
    inventory_policy = models.CharField("سیاست کسر موجودی", max_length=12, choices=INVENTORY_POLICIES, default="placed")
    low_stock_threshold = models.PositiveIntegerField("آستانه هشدار موجودی کم", default=5)

    # contact / payment info
    announcement_text = models.CharField(
        "متن نوار اعلان", max_length=200, blank=True, help_text="خالی = متن ارسال رایگان به‌صورت خودکار ساخته می‌شود")
    support_phone = models.CharField("تلفن پشتیبانی / همراه پاسخ‌گو", max_length=40, blank=True)
    support_email = models.EmailField("ایمیل پشتیبانی", blank=True)
    legal_business_name = models.CharField(
        "نام شخص یا کسب‌وکار پاسخ‌گو (مطابق مدارک پذیرندگی)", max_length=160, blank=True,
        help_text="فقط نام واقعی شخص/کسب‌وکار مسئول را مطابق وضعیت قانونی و مدارک پذیرندگی وارد کنید؛ نام ساختگی وارد نکنید.",
    )
    business_address = models.TextField(
        "نشانی واقعی محل فعالیت", blank=True,
        help_text="نشانی کامل و واقعی محل فعالیت را وارد کنید؛ این نشانی در صفحه تماس با ما نمایش داده می‌شود.",
    )
    business_postal_code = models.CharField(
        "کد پستی محل فعالیت", max_length=10, blank=True,
        help_text="کد پستی واقعی همان نشانی را وارد کنید.",
    )
    business_phone = models.CharField(
        "تلفن ثابت محل فعالیت", max_length=40, blank=True,
        help_text="در صورت وجود، شماره ثابت قابل پاسخ‌گویی را وارد کنید.",
    )
    support_hours = models.CharField(
        "ساعات پاسخ‌گویی", max_length=120, blank=True,
        help_text="فقط ساعت‌هایی را وارد کنید که واقعاً امکان پاسخ‌گویی دارید.",
    )
    instagram_url = models.URLField("لینک اینستاگرام", blank=True)
    telegram_url = models.URLField("لینک تلگرام", blank=True)
    card_to_card_info = models.TextField(
        "اطلاعات کارت‌به‌کارت", blank=True,
        help_text="در صفحه تأیید سفارش به مشتری نمایش داده می‌شود. مدیر پرداخت را دستی تأیید می‌کند.")
    returns_policy = models.TextField(
        "متن شرایط بازگشت کالا", blank=True,
        default="در صورت وجود مشکل در سفارش، از طریق پشتیبانی با شماره سفارش با ما تماس بگیرید.",
        help_text="متن این بخش در صفحه عمومی شرایط بازگشت کالا نمایش داده می‌شود.")
    enamad_embed_code = models.TextField(
        "کد نمایش اینماد", blank=True,
        help_text="کد رسمی دریافتی از پنل اینماد را اینجا قرار بده؛ فقط کد رسمی و مورداعتماد را وارد کن. در فوتر سایت نمایش داده می‌شود.")

    # wheel
    wheel_enabled = models.BooleanField("گردونه شانس فعال باشد", default=True)

    # popup
    popup_enabled = models.BooleanField("نمایش پاپ‌آپ در صفحه اصلی", default=True)
    popup_heading = models.CharField("عنوان پاپ‌آپ", max_length=120, blank=True, default="ارسال رایگان 🚚")
    popup_text = models.CharField(
        "متن پاپ‌آپ", max_length=260, blank=True, default="برای خریدهای بالای {amount} تومان، ارسال سفارش شما رایگان است.",
        help_text="عبارت {amount} را بنویسید تا خودکار با «حداقل خرید برای ارسال رایگان» جایگزین شود. "
                  "اگر ارسال رایگان غیرفعال (۰) باشد، پاپ‌آپی که {amount} دارد نمایش داده نمی‌شود.")
    popup_delay_seconds = models.PositiveSmallIntegerField("تأخیر نمایش (ثانیه)", default=2)
    popup_button_text = models.CharField("متن دکمه پاپ‌آپ", max_length=40, default="مشاهده محصولات")
    popup_destination = models.CharField(
        "مقصد دکمه پاپ‌آپ", max_length=300, default="/products/", validators=[validate_destination])
    popup_defaults_applied = models.BooleanField(default=False, editable=False)

    class Meta:
        verbose_name = "تنظیمات فروشگاه"
        verbose_name_plural = "تنظیمات فروشگاه"

    def __str__(self):
        return "تنظیمات فروشگاه"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete("melvia:site-settings:v1")

    @classmethod
    def load(cls) -> "SiteSettings":
        key = "melvia:site-settings:v1"
        obj = cache.get(key)
        if obj is None:
            obj, _ = cls.objects.get_or_create(pk=1)
            cache.set(key, obj, 180)
        return obj


class Banner(models.Model):
    POSITIONS = [("promo", "بنر مناسبتی صفحه اصلی")]
    position = models.CharField("محل نمایش", max_length=10, choices=POSITIONS, default="promo")
    title = models.CharField("عنوان", max_length=120)
    subtitle = models.CharField("زیرعنوان", max_length=240, blank=True)
    button_text = models.CharField("متن دکمه", max_length=40, default="مشاهده پیشنهادها")
    link = models.CharField("لینک مقصد", max_length=300, default="/products/?sort=discount", validators=[validate_destination])
    image = WebPImageField("تصویر (اختیاری)", upload_to="banners/", blank=True, max_size=1920)
    sort_order = models.PositiveSmallIntegerField("ترتیب", default=0)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        ordering = ["sort_order", "-id"]
        verbose_name = "بنر"
        verbose_name_plural = "بنرها"

    def __str__(self):
        return self.title


class HomepageSection(models.Model):
    SHEGLAM = "sheglam"
    BEST_SELLERS = "best_sellers"
    PICKS = "picks"
    WHEEL = "wheel"
    TOP_RATED = "top_rated"
    MOST_DISCOUNTED = "most_discounted"
    FAVORITES = "favorites"
    ABOUT = "about"
    SECTION_TYPES = [
        (SHEGLAM, "محصولات شیگلم"),
        (BEST_SELLERS, "پرفروش‌ترین محصولات"),
        (PICKS, "منتخب ملویا"),
        (WHEEL, "گردونه شانس"),
        (TOP_RATED, "ترندها"),
        (MOST_DISCOUNTED, "پرتخفیف‌ترین‌ها"),
        (FAVORITES, "موردعلاقه‌ها"),
        (ABOUT, "درباره ملویا"),
    ]
    METHODS = [
        ("none", "بدون انتخاب محصول"),
        ("brand", "بر اساس برند"),
        ("category", "بر اساس دسته‌بندی"),
        ("best_selling", "پرفروش‌ترین بر اساس فروش واقعی"),
        ("top_rated", "ترندها بر اساس نظرهای تأییدشده"),
        ("most_discounted", "بیشترین درصد تخفیف واقعی"),
        ("most_favorited", "بیشترین علاقه‌مندی ثبت‌شده"),
        ("manual", "انتخاب دستی محصولات"),
        ("collection", "بر اساس مجموعه محصولات"),
    ]

    section_type = models.CharField("نوع بخش", max_length=20, choices=SECTION_TYPES, unique=True)
    title = models.CharField("عنوان نمایشی", max_length=100)
    selection_method = models.CharField("روش انتخاب محصولات", max_length=20, choices=METHODS, default="none")
    brand = models.ForeignKey("catalog.Brand", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="homepage_sections", verbose_name="برند")
    category = models.ForeignKey("catalog.Category", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="homepage_sections", verbose_name="دسته‌بندی")
    collection = models.ForeignKey("catalog.ProductCollection", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="homepage_sections", verbose_name="مجموعه محصولات")
    products = models.ManyToManyField("catalog.Product", blank=True, related_name="homepage_sections", verbose_name="محصولات منتخب")
    product_limit = models.PositiveSmallIntegerField("تعداد محصولات", default=6)
    description = models.TextField("متن توضیحی", blank=True)
    image = WebPImageField("تصویر اصلی بخش", upload_to="homepage/", blank=True, max_size=1600)
    secondary_image = WebPImageField("تصویر دوم (اختیاری)", upload_to="homepage/", blank=True, max_size=1200)
    button_text = models.CharField("متن دکمه", max_length=50, blank=True)
    destination = models.CharField("لینک مقصد", max_length=300, blank=True, validators=[validate_destination])
    sort_order = models.PositiveSmallIntegerField("ترتیب نمایش", default=0)
    is_active = models.BooleanField("نمایش در سایت", default=True)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "بخش صفحه اصلی"
        verbose_name_plural = "بخش‌های صفحه اصلی"

    def __str__(self):
        return self.title

    def clean(self):
        if self.product_limit < 1 or self.product_limit > 24:
            raise ValidationError({"product_limit": "تعداد محصولات باید بین ۱ تا ۲۴ باشد."})


class NewsletterSubscriber(models.Model):
    email = models.EmailField("ایمیل", unique=True)
    is_active = models.BooleanField("فعال", default=True)
    created_at = models.DateTimeField("تاریخ عضویت", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "مشترک خبرنامه"
        verbose_name_plural = "مشترکین خبرنامه"

    def __str__(self):
        return self.email


class IntegrationSettings(models.Model):
    """Singleton configuration for payment, CAPTCHA, shipping and SMS providers.

    Secret credentials are encrypted at rest and are never rendered back to the browser.
    """

    SMS_PROVIDERS = [
        ("mediana", "مدیانا (OTP و پیامک اطلاع‌رسانی)"),
        ("generic", "سرویس پیامک با API عمومی"),
    ]

    # Google reCAPTCHA v2 checkbox
    recaptcha_enabled = models.BooleanField("فعال‌سازی Google reCAPTCHA", default=False)
    recaptcha_site_key = models.CharField("Site key عمومی reCAPTCHA", max_length=255, blank=True)
    recaptcha_secret_enc = models.TextField(blank=True, editable=False)

    # ZarinPal
    zarinpal_enabled = models.BooleanField("فعال‌سازی زرین‌پال", default=False)
    zarinpal_sandbox = models.BooleanField("محیط آزمایشی زرین‌پال", default=True)
    zarinpal_merchant_enc = models.TextField(blank=True, editable=False)

    # SnappPay (installment/credit payment; merchant onboarding required)
    snappay_enabled = models.BooleanField("فعال‌سازی اسنپ‌پی", default=False)
    snappay_base_url = models.URLField("آدرس API اسنپ‌پی", default="https://staging-api.snapppay.ir", blank=True)
    snappay_client_id_enc = models.TextField(blank=True, editable=False)
    snappay_client_secret_enc = models.TextField(blank=True, editable=False)
    snappay_username_enc = models.TextField(blank=True, editable=False)
    snappay_password_enc = models.TextField(blank=True, editable=False)

    # SMS
    sms_provider = models.CharField("سرویس‌دهنده پیامک", max_length=12, choices=SMS_PROVIDERS, default="generic")
    sms_enabled = models.BooleanField("فعال‌سازی پیامک", default=False)
    sms_order_notifications = models.BooleanField("ارسال پیامک ثبت سفارش", default=True)
    sms_api_url = models.URLField("آدرس API پیامک عمومی", default="https://api.free-sms.ir/v1/send")
    sms_sender_line = models.CharField("خط خدماتی / شماره ارسال‌کننده", max_length=40, blank=True)
    sms_api_key_enc = models.TextField(blank=True, editable=False)
    sms_timeout = models.PositiveSmallIntegerField("مهلت اتصال پیامک (ثانیه)", default=6)
    mediana_api_url = models.URLField("آدرس API مدیانا", default="https://api.mediana.ir")
    mediana_api_key_enc = models.TextField(blank=True, editable=False)
    mediana_otp_pattern_code = models.CharField("کد پترن OTP مدیانا", max_length=120, blank=True)
    mediana_timeout = models.PositiveSmallIntegerField("مهلت اتصال مدیانا (ثانیه)", default=8)

    # Generic shipping carrier REST API
    shipping_api_enabled = models.BooleanField("فعال‌سازی API شرکت حمل", default=False)
    shipping_carrier_name = models.CharField("نام شرکت حمل متصل", max_length=60, default="شرکت حمل")
    shipping_api_url = models.URLField("آدرس کامل API ثبت مرسوله", blank=True)
    shipping_auth_header = models.CharField("نام هدر احراز هویت", max_length=80, default="Authorization")
    shipping_auth_prefix = models.CharField("پیشوند توکن", max_length=40, default="Bearer ")
    shipping_api_token_enc = models.TextField(blank=True, editable=False)
    shipping_http_method = models.CharField("روش درخواست", max_length=4, choices=[("POST", "POST"), ("PUT", "PUT")], default="POST")
    shipping_tracking_path = models.CharField("مسیر کد رهگیری در پاسخ JSON", max_length=120, default="data.trackingCode")
    shipping_payload_template = models.TextField(
        "قالب JSON درخواست ارسال",
        default='{"order_id":"{tracking_code}","name":"{full_name}","mobile":"{phone}","province":"{province}","city":"{city}","address":"{address}","postal_code":"{postal_code}","amount":"{total}","items":"{items}"}',
        help_text="متغیرها: {tracking_code}, {full_name}, {phone}, {province}, {city}, {address}, {postal_code}, {total}, {items}")
    shipping_timeout = models.PositiveSmallIntegerField("مهلت اتصال شرکت حمل (ثانیه)", default=12)

    class Meta:
        verbose_name = "تنظیمات اتصال سرویس‌ها"
        verbose_name_plural = "تنظیمات اتصال سرویس‌ها"

    def __str__(self):
        return "تنظیمات اتصال سرویس‌ها"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def set_secret(self, field: str, value: str) -> None:
        from .secrets import encrypt_secret
        if value and value.strip():
            setattr(self, field, encrypt_secret(value))

    def get_secret(self, field: str) -> str:
        from .secrets import decrypt_secret
        return decrypt_secret(getattr(self, field, ""))

    def has_secret(self, field: str) -> bool:
        return bool(self.get_secret(field))
