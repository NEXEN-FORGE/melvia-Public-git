from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.cache import cache
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from core.fields import WebPImageField

from .constants import is_forbidden_category

hex_validator = RegexValidator(r"^#[0-9A-Fa-f]{6}$", "کد رنگ باید به شکل #RRGGBB باشد.")


def make_unique_slug(instance, source: str) -> str:
    base = slugify(source, allow_unicode=True) or "item"
    slug, n = base, 2
    qs = type(instance).objects.exclude(pk=instance.pk)
    while qs.filter(slug=slug).exists():
        slug = f"{base}-{n}"
        n += 1
    return slug


class Brand(models.Model):
    name = models.CharField("نام فارسی برند", max_length=100, unique=True)
    english_name = models.CharField("نام انگلیسی برند", max_length=100, blank=True)
    slug = models.SlugField("نامک", max_length=120, unique=True, allow_unicode=True, blank=True)
    logo = WebPImageField("لوگوی برند", upload_to="brands/", blank=True, max_size=800)
    description = models.TextField("توضیحات", blank=True)
    sort_order = models.PositiveSmallIntegerField("ترتیب", default=0)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name = "برند"
        verbose_name_plural = "برندها"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = make_unique_slug(self, self.english_name or self.name)
        super().save(*args, **kwargs)


class ProductCollection(models.Model):
    name = models.CharField("نام مجموعه", max_length=120, unique=True)
    slug = models.SlugField("نامک", max_length=140, unique=True, allow_unicode=True, blank=True)
    description = models.TextField("توضیحات", blank=True)
    products = models.ManyToManyField("Product", blank=True, related_name="collections", verbose_name="محصولات")
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "مجموعه محصولات"
        verbose_name_plural = "مجموعه‌های محصولات"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = make_unique_slug(self, self.name)
        super().save(*args, **kwargs)


CATEGORY_PUBLIC_KEYS = {
    "lips": "lip-makeup",
    "tools": "makeup-tools",
    "skin": "skincare",
    "eyes": "eye-makeup",
    "face": "face-makeup",
    "art": "paintings",
}


class Category(models.Model):
    name = models.CharField("نام دسته", max_length=80, unique=True)
    slug = models.SlugField("نامک", max_length=100, unique=True, allow_unicode=True, blank=True)
    icon_key = models.CharField("کلید آیکن", max_length=20, blank=True, help_text="lips, tools, skin, eyes, face, art")
    image = WebPImageField("تصویر دایره‌ای (اختیاری)", upload_to="categories/", blank=True, max_size=600)
    sort_order = models.PositiveSmallIntegerField("ترتیب", default=0)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "دسته‌بندی"
        verbose_name_plural = "دسته‌بندی‌ها"

    def __str__(self):
        return self.name

    @property
    def public_key(self):
        """Short, readable public route key; database slugs remain untouched."""
        return CATEGORY_PUBLIC_KEYS.get(self.icon_key, self.slug)

    def get_absolute_url(self):
        return reverse("catalog:category", kwargs={"category_slug": self.public_key})

    def clean(self):
        if is_forbidden_category(self.name):
            raise ValidationError({"name": "این دسته‌بندی در فروشگاه ملویا مجاز نیست."})

    def save(self, *args, **kwargs):
        self.full_clean_forbidden()
        if not self.slug:
            self.slug = make_unique_slug(self, self.name)
        super().save(*args, **kwargs)

    def full_clean_forbidden(self):
        if is_forbidden_category(self.name):
            raise ValidationError("این دسته‌بندی در فروشگاه ملویا مجاز نیست.")

    @property
    def static_image(self):
        """Path under static/ for the bundled circular artwork, if any."""
        if self.icon_key in {"lips", "tools", "skin", "eyes", "face"}:
            return "img/cat/tools.webp" if self.icon_key == "tools" else f"img/cat/{self.icon_key}.webp"
        return ""


class Product(models.Model):
    ACTIVE, DRAFT, HIDDEN = "active", "draft", "hidden"
    STATUSES = [(ACTIVE, "فعال"), (DRAFT, "پیش‌نویس"), (HIDDEN, "مخفی")]

    name = models.CharField("نام محصول", max_length=160)
    slug = models.SlugField("نامک", max_length=180, unique=True, allow_unicode=True, blank=True)
    sku = models.CharField("کد کالا (SKU)", max_length=40, unique=True)
    category = models.ForeignKey(Category, verbose_name="دسته‌بندی", on_delete=models.PROTECT, related_name="products")
    brand = models.ForeignKey(Brand, verbose_name="برند", null=True, blank=True, on_delete=models.SET_NULL, related_name="products")
    description = models.TextField("توضیحات", blank=True)
    homepage_order = models.PositiveSmallIntegerField("ترتیب نمایش در انتخاب‌های دستی", default=0,
        help_text="عدد کمتر زودتر نمایش داده می‌شود؛ برای مرتب‌سازی منتخب‌های ملویا و مجموعه‌ها.")
    price = models.PositiveIntegerField("قیمت فعلی (تومان)")
    compare_price = models.PositiveIntegerField("قیمت قبل از تخفیف (تومان)", null=True, blank=True)
    image = WebPImageField("تصویر اصلی", upload_to="products/", blank=True, max_size=1400)
    stock = models.PositiveIntegerField("موجودی", default=0, help_text="برای محصولات دارای تنوع رنگ، موجودی از تنوع‌ها محاسبه می‌شود.")
    status = models.CharField("وضعیت", max_length=8, choices=STATUSES, default=DRAFT)
    is_featured = models.BooleanField("محصول ویژه", default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "محصول"
        verbose_name_plural = "محصولات"

    def __str__(self):
        return self.name

    def clean(self):
        if self.compare_price is not None and self.compare_price <= self.price:
            raise ValidationError({"compare_price": "قیمت قبلی باید بیشتر از قیمت فعلی باشد (یا خالی بماند)."})

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = make_unique_slug(self, self.name)
        super().save(*args, **kwargs)
        cache.delete("melvia:hunt-product-url:v1")

    def delete(self, *args, **kwargs):
        result = super().delete(*args, **kwargs)
        cache.delete("melvia:hunt-product-url:v1")
        return result

    def get_absolute_url(self):
        return reverse("catalog:detail", args=[self.slug])

    @property
    def discount_percent(self) -> int:
        if self.compare_price and self.compare_price > self.price:
            return round((self.compare_price - self.price) * 100 / self.compare_price)
        return 0

    @property
    def active_variants(self):
        return [v for v in self.variants.all() if v.is_active]

    @property
    def has_variants(self) -> bool:
        return bool(self.active_variants)

    @property
    def total_stock(self) -> int:
        if self.has_variants:
            return sum(v.stock for v in self.active_variants)
        return self.stock

    @property
    def in_stock(self) -> bool:
        return self.total_stock > 0

    def available_for(self, variant) -> int:
        if variant is not None:
            return variant.stock if variant.is_active else 0
        return 0 if self.has_variants else self.stock

    @property
    def display_image(self):
        return self.image.url if self.image else ""


class ProductVariant(models.Model):
    FINISH_CHOICES = [
        ("standard", "معمولی"),
        ("matte", "مات"),
        ("satin", "ساتن"),
        ("gloss", "براق"),
        ("shimmer", "شاین‌دار"),
        ("glitter", "اکلیلی"),
        ("metallic", "متالیک"),
        ("pearl", "مرواریدی"),
        ("duochrome", "دو‌رنگ / تغییررنگ‌دهنده"),
    ]

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants", verbose_name="محصول")
    color_name = models.CharField("نام رنگ", max_length=50)
    hex_color = models.CharField("کد رنگ", max_length=7, default="#C69A68", validators=[hex_validator])
    finish = models.CharField("جلوه رنگ", max_length=16, choices=FINISH_CHOICES, default="standard")
    image = WebPImageField("تصویر این رنگ", upload_to="variants/", blank=True, max_size=1400)
    stock = models.PositiveIntegerField("موجودی این رنگ", default=0)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "تنوع رنگ"
        verbose_name_plural = "تنوع‌های رنگ"
        constraints = [models.UniqueConstraint(fields=["product", "color_name"], name="uniq_variant_color")]

    def __str__(self):
        return f"{self.product.name} - {self.color_name}"

    def save(self, *args, **kwargs):
        product_id = self.product_id
        super().save(*args, **kwargs)
        if product_id:
            Product.objects.filter(pk=product_id).update(updated_at=timezone.now())

    def delete(self, *args, **kwargs):
        product_id = self.product_id
        result = super().delete(*args, **kwargs)
        if product_id:
            Product.objects.filter(pk=product_id).update(updated_at=timezone.now())
        return result

    @property
    def finish_display(self):
        return self.get_finish_display()

    @property
    def display_image(self):
        if self.image:
            return self.image.url
        return self.product.display_image


class ProductImage(models.Model):
    """Additional product-gallery image; a product may have up to 30 gallery images."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="gallery_images", verbose_name="محصول")
    image = WebPImageField("تصویر", upload_to="products/gallery/", max_size=1400, quality=80)
    caption = models.CharField("توضیح کوتاه تصویر", max_length=120, blank=True)
    alt_text = models.CharField("متن جایگزین تصویر", max_length=160, blank=True)
    sort_order = models.PositiveSmallIntegerField("ترتیب نمایش", default=0)
    is_active = models.BooleanField("نمایش در سایت", default=True)
    created_at = models.DateTimeField("تاریخ افزودن", auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "تصویر گالری محصول"
        verbose_name_plural = "تصاویر گالری محصولات"

    def __str__(self):
        return self.caption or f"تصویر {self.product.name}"

    def save(self, *args, **kwargs):
        product_id = self.product_id
        super().save(*args, **kwargs)
        if product_id:
            Product.objects.filter(pk=product_id).update(updated_at=timezone.now())

    def delete(self, *args, **kwargs):
        product_id = self.product_id
        result = super().delete(*args, **kwargs)
        if product_id:
            Product.objects.filter(pk=product_id).update(updated_at=timezone.now())
        return result


class StockMovement(models.Model):
    ORDER, ORDER_CANCEL, POS, MANUAL = "order", "order_cancel", "pos", "manual"
    REASONS = [(ORDER, "فروش آنلاین"), (ORDER_CANCEL, "بازگشت بابت لغو"), (POS, "فروش حضوری"), (MANUAL, "اصلاح دستی")]

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="movements", verbose_name="محصول")
    variant = models.ForeignKey(ProductVariant, null=True, blank=True, on_delete=models.SET_NULL, verbose_name="تنوع")
    delta = models.IntegerField("تغییر")
    reason = models.CharField("دلیل", max_length=14, choices=REASONS)
    reference = models.CharField("مرجع", max_length=40, blank=True)
    note = models.CharField("یادداشت", max_length=200, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "گردش انبار"
        verbose_name_plural = "گردش انبار"

    def __str__(self):
        return f"{self.product} {self.delta:+d}"


class Review(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField("امتیاز", validators=[MinValueValidator(1), MaxValueValidator(5)])
    text = models.TextField("متن نظر", max_length=1500)
    is_approved = models.BooleanField("تأیید شده", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "نظر"
        verbose_name_plural = "نظرات"
        constraints = [models.UniqueConstraint(fields=["product", "user"], name="one_review_per_user_product")]

    def __str__(self):
        return f"{self.product} ({self.rating}/5)"


class ProductFavorite(models.Model):
    """One like per signed-in account and product, persisted for popularity counts."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="favorite_records", verbose_name="محصول")
    visitor_key = models.CharField("شناسه نشست بازدیدکننده", max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "علاقه‌مندی محصول"
        verbose_name_plural = "علاقه‌مندی‌های محصولات"
        constraints = [models.UniqueConstraint(fields=["product", "visitor_key"], name="one_favorite_per_visitor_product")]

    def __str__(self):
        return f"{self.product} — علاقه‌مندی"
