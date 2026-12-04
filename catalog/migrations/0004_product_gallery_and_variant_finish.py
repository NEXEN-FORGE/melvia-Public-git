# Add product gallery images and cosmetic finish types for product color variants.
import core.fields
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0003_productfavorite"),
    ]

    operations = [
        migrations.AddField(
            model_name="productvariant",
            name="finish",
            field=models.CharField(
                choices=[
                    ("standard", "معمولی"),
                    ("matte", "مات"),
                    ("satin", "ساتن"),
                    ("gloss", "براق"),
                    ("shimmer", "شاین‌دار"),
                    ("glitter", "اکلیلی"),
                    ("metallic", "متالیک"),
                    ("pearl", "مرواریدی"),
                    ("duochrome", "دو‌رنگ / تغییررنگ‌دهنده"),
                ],
                default="standard",
                max_length=16,
                verbose_name="جلوه رنگ",
            ),
        ),
        migrations.CreateModel(
            name="ProductImage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("image", core.fields.WebPImageField(max_size=1400, quality=80, upload_to="products/gallery/", verbose_name="تصویر")),
                ("caption", models.CharField(blank=True, max_length=120, verbose_name="توضیح کوتاه تصویر")),
                ("alt_text", models.CharField(blank=True, max_length=160, verbose_name="متن جایگزین تصویر")),
                ("sort_order", models.PositiveSmallIntegerField(default=0, verbose_name="ترتیب نمایش")),
                ("is_active", models.BooleanField(default=True, verbose_name="نمایش در سایت")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="تاریخ افزودن")),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="gallery_images", to="catalog.product", verbose_name="محصول")),
            ],
            options={
                "verbose_name": "تصویر گالری محصول",
                "verbose_name_plural": "تصاویر گالری محصولات",
                "ordering": ["sort_order", "id"],
            },
        ),
    ]
