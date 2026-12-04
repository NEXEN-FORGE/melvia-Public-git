# Homepage sections configured from the Melvia dashboard.
import core.fields
import core.models
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0001_initial"),
        ("catalog", "0002_brand_collection_product_brand"),
    ]

    operations = [
        migrations.CreateModel(
            name="HomepageSection",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("section_type", models.CharField(choices=[("sheglam", "محصولات شیگلم"), ("best_sellers", "پرفروش‌ترین محصولات"), ("picks", "منتخب ملویا"), ("wheel", "گردونه شانس"), ("top_rated", "بالاترین امتیازها"), ("about", "درباره ملویا")], max_length=20, unique=True, verbose_name="نوع بخش")),
                ("title", models.CharField(max_length=100, verbose_name="عنوان نمایشی")),
                ("selection_method", models.CharField(choices=[("none", "بدون انتخاب محصول"), ("brand", "بر اساس برند"), ("category", "بر اساس دسته‌بندی"), ("best_selling", "پرفروش‌ترین بر اساس فروش واقعی"), ("top_rated", "بالاترین امتیاز بر اساس نظر واقعی"), ("manual", "انتخاب دستی محصولات"), ("collection", "بر اساس مجموعه محصولات")], default="none", max_length=20, verbose_name="روش انتخاب محصولات")),
                ("product_limit", models.PositiveSmallIntegerField(default=6, verbose_name="تعداد محصولات")),
                ("description", models.TextField(blank=True, verbose_name="متن توضیحی")),
                ("image", core.fields.WebPImageField(blank=True, max_size=1600, quality=82, upload_to="homepage/", verbose_name="تصویر اصلی بخش")),
                ("secondary_image", core.fields.WebPImageField(blank=True, max_size=1200, quality=82, upload_to="homepage/", verbose_name="تصویر دوم (اختیاری)")),
                ("button_text", models.CharField(blank=True, max_length=50, verbose_name="متن دکمه")),
                ("destination", models.CharField(blank=True, max_length=300, validators=[core.models.validate_destination], verbose_name="لینک مقصد")),
                ("sort_order", models.PositiveSmallIntegerField(default=0, verbose_name="ترتیب نمایش")),
                ("is_active", models.BooleanField(default=True, verbose_name="نمایش در سایت")),
                ("brand", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="homepage_sections", to="catalog.brand", verbose_name="برند")),
                ("category", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="homepage_sections", to="catalog.category", verbose_name="دسته‌بندی")),
                ("collection", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="homepage_sections", to="catalog.productcollection", verbose_name="مجموعه محصولات")),
                ("products", models.ManyToManyField(blank=True, related_name="homepage_sections", to="catalog.product", verbose_name="محصولات منتخب")),
            ],
            options={
                "verbose_name": "بخش صفحه اصلی",
                "verbose_name_plural": "بخش‌های صفحه اصلی",
                "ordering": ["sort_order", "id"],
            },
        ),
    ]
