# Generated for Melvia brand and product collection support.
import core.fields
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Brand",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100, unique=True, verbose_name="نام فارسی برند")),
                ("english_name", models.CharField(blank=True, max_length=100, verbose_name="نام انگلیسی برند")),
                ("slug", models.SlugField(allow_unicode=True, blank=True, max_length=120, unique=True, verbose_name="نامک")),
                ("logo", core.fields.WebPImageField(blank=True, max_size=800, quality=82, upload_to="brands/", verbose_name="لوگوی برند")),
                ("description", models.TextField(blank=True, verbose_name="توضیحات")),
                ("sort_order", models.PositiveSmallIntegerField(default=0, verbose_name="ترتیب")),
                ("is_active", models.BooleanField(default=True, verbose_name="فعال")),
            ],
            options={
                "verbose_name": "برند",
                "verbose_name_plural": "برندها",
                "ordering": ["sort_order", "name"],
            },
        ),
        migrations.CreateModel(
            name="ProductCollection",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120, unique=True, verbose_name="نام مجموعه")),
                ("slug", models.SlugField(allow_unicode=True, blank=True, max_length=140, unique=True, verbose_name="نامک")),
                ("description", models.TextField(blank=True, verbose_name="توضیحات")),
                ("is_active", models.BooleanField(default=True, verbose_name="فعال")),
                ("products", models.ManyToManyField(blank=True, related_name="collections", to="catalog.product", verbose_name="محصولات")),
            ],
            options={
                "verbose_name": "مجموعه محصولات",
                "verbose_name_plural": "مجموعه‌های محصولات",
                "ordering": ["name"],
            },
        ),
        migrations.AddField(
            model_name="product",
            name="brand",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="products", to="catalog.brand", verbose_name="برند"),
        ),
        migrations.AddField(
            model_name="product",
            name="homepage_order",
            field=models.PositiveSmallIntegerField(default=0, help_text="عدد کمتر زودتر نمایش داده می‌شود؛ برای مرتب‌سازی منتخب‌های ملویا و مجموعه‌ها.", verbose_name="ترتیب نمایش در انتخاب‌های دستی"),
        ),
    ]
