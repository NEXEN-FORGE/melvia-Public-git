from django.db import models
from django.core.cache import cache

from orders.models import Coupon


class Prize(models.Model):
    NONE, PERCENT, FIXED, FREE_SHIPPING = "none", "percent", "fixed", "free_shipping"
    KINDS = [(NONE, "پوچ (بدون جایزه)"), (PERCENT, "تخفیف درصدی"), (FIXED, "تخفیف مبلغ ثابت"), (FREE_SHIPPING, "ارسال رایگان")]

    label = models.CharField("عنوان روی گردونه", max_length=40)
    kind = models.CharField("نوع جایزه", max_length=14, choices=KINDS)
    value = models.DecimalField("مقدار (درصد یا تومان)", max_digits=10, decimal_places=2, default=0,
                                help_text="برای درصد می‌توان اعشار داد، مثلاً ۲٫۲۵")
    weight = models.PositiveIntegerField("وزن شانس", default=10, help_text="عدد بزرگ‌تر = شانس بیشتر (فقط برای چرخش دوم به بعد)")
    min_order = models.PositiveIntegerField("حداقل سفارش برای استفاده (تومان)", default=0)
    valid_days = models.PositiveSmallIntegerField("اعتبار کد (روز)", default=14)
    color = models.CharField("رنگ برش", max_length=7, default="#603526")
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "جایزه گردونه"
        verbose_name_plural = "جوایز گردونه"

    def __str__(self):
        return self.label

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        cache.delete("melvia:wheel-prizes:v1")

    def delete(self, *args, **kwargs):
        result = super().delete(*args, **kwargs)
        cache.delete("melvia:wheel-prizes:v1")
        return result


class Spin(models.Model):
    """One row per spin. Each phone number gets at most 2 spins; spin #1 is always the empty prize."""
    phone = models.CharField(max_length=11, db_index=True)
    sequence = models.PositiveSmallIntegerField(default=1)
    forced_empty = models.BooleanField(default=False)
    device_id = models.CharField(max_length=64, db_index=True, blank=True)
    ip_hash = models.CharField(max_length=32, db_index=True)
    prize = models.ForeignKey(Prize, on_delete=models.PROTECT, related_name="spins")
    coupon = models.OneToOneField(Coupon, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "نتیجه گردونه"
        verbose_name_plural = "نتایج گردونه"
        constraints = [models.UniqueConstraint(fields=["phone", "sequence"], name="uniq_spin_phone_sequence")]


class HuntPage(models.Model):
    """One of the storefront pages containing a hidden ticket."""
    key = models.SlugField("شناسه صفحه", max_length=24, unique=True, help_text="شناسه یکتا با حروف انگلیسی؛ برای صفحه‌های جدید یک شناسه تازه انتخاب کن.")
    label = models.CharField("عنوان در فهرست بلیت‌ها", max_length=80)
    url_path = models.CharField("آدرس صفحه", max_length=300, help_text="آدرس داخلی با / شروع شود؛ مثل /products/")
    sort_order = models.PositiveSmallIntegerField("ترتیب نمایش", default=0)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "صفحه دارای بلیت مخفی"
        verbose_name_plural = "صفحه‌های دارای بلیت مخفی"

    def clean(self):
        from django.core.exceptions import ValidationError
        if not self.url_path.startswith("/") or self.url_path.startswith("//"):
            raise ValidationError({"url_path": "آدرس باید یک مسیر داخلی باشد و با / شروع شود."})

    def __str__(self):
        return self.label

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        cache.delete("melvia:hunt-pages:v1")

    def delete(self, *args, **kwargs):
        result = super().delete(*args, **kwargs)
        cache.delete("melvia:hunt-pages:v1")
        return result


class HuntSettings(models.Model):
    """Editable Persian copy and behavior labels for the shared ticket panel."""
    panel_title = models.CharField("عنوان بخش بلیت‌یابی", max_length=100, default="🎡 بلیت‌ها رو پیدا کن!")
    intro_text = models.CharField(
        "توضیح بلیت‌یابی", max_length=300,
        default="تو هر بخش سایت یه بلیت کوچیک و کم‌رنگ قایم شده 🔎 پیداش کن و بزن روش. با ۵ بلیت، گردونه‌ی شانس باز می‌شه."
    )
    sample_text = models.CharField(
        "متن نمونه بلیت", max_length=300,
        default="بلیت اینجوریه: یه 🎫 ریز و کم‌رنگ که جاش هر بار فرق می‌کنه. نشونش دادم تا بشناسی!"
    )
    hint_button_text = models.CharField("متن دکمه راهنما", max_length=120, default="💡 راهنمایی: بلیت این صفحه کجاست؟")
    hint_note = models.CharField("توضیح محدودیت راهنما", max_length=180, default="راهنما فقط یک‌بار برای هر مرورگر قابل استفاده است.")
    checklist_title = models.CharField("عنوان فهرست بلیت‌ها", max_length=80, default="بلیت‌های پیدا شده")
    wheel_preview_title = models.CharField("عنوان پیش‌نمایش گردونه", max_length=80, default="نمونه‌ی گردونه‌ی شانس")
    wheel_preview_text = models.CharField(
        "توضیح پیش‌نمایش گردونه", max_length=300,
        default="گردونه‌ی شانس (بعد از ۵ بلیت): تخفیف ۲ تا ۴٪، و یه خونه هم «پوچ»ه 😉 چرخش اول نمایشی و آزمایشی است و یک شانس واقعی بعد از آن داری."
    )
    wheel_open_title = models.CharField("عنوان گردونه بازشده", max_length=80, default="🎡 گردونه باز شد!")
    phone_placeholder = models.CharField("متن راهنمای شماره موبایل", max_length=80, default="09123456789")
    spin_button_text = models.CharField("متن دکمه چرخش", max_length=40, default="بچرخون")
    demo_result_title = models.CharField("عنوان نتیجه نمایشی", max_length=80, default="چرخش آزمایشی: پوچ 😅")
    demo_result_text = models.CharField(
        "توضیح نتیجه نمایشی", max_length=300,
        default="این فقط یک چرخش نمایشی بود و جزو قرعه‌کشی واقعی نیست؛ حالا یک شانس واقعی داری!"
    )
    second_chance_text = models.CharField(
        "توضیح شانس دوم", max_length=240,
        default="این بار شانس با شما یار نبود. از پیشنهادهای دیگر ملویا دیدن کنید."
    )
    celebration_sound_enabled = models.BooleanField("صدای جشن بعد از برد فعال باشد", default=True)

    class Meta:
        verbose_name = "تنظیمات بلیت‌یابی و گردونه"
        verbose_name_plural = "تنظیمات بلیت‌یابی و گردونه"

    def __str__(self):
        return "تنظیمات بلیت‌یابی و گردونه"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete("melvia:hunt-settings:v1")

    @classmethod
    def load(cls):
        key = "melvia:hunt-settings:v1"
        obj = cache.get(key)
        if obj is None:
            obj, _ = cls.objects.get_or_create(pk=1)
            cache.set(key, obj, 180)
        return obj
