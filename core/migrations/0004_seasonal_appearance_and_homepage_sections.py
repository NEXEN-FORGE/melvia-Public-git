# Seasonal storefront modes, global favorites and most-discounted homepage section.
import core.models
from django.db import migrations, models


def seed_seasonal_homepage(apps, schema_editor):
    HomepageSection = apps.get_model("core", "HomepageSection")
    SiteAppearance = apps.get_model("core", "SiteAppearance")

    SiteAppearance.objects.get_or_create(pk=1)
    HomepageSection.objects.filter(section_type="top_rated").update(title="ترندها")

    HomepageSection.objects.get_or_create(
        section_type="most_discounted",
        defaults={
            "title": "پرتخفیف‌ترین‌ها",
            "selection_method": "most_discounted",
            "product_limit": 6,
            "sort_order": 35,
            "button_text": "مشاهده محصولات تخفیف‌دار",
            "destination": "/products/?sort=discount",
            "is_active": True,
        },
    )
    HomepageSection.objects.get_or_create(
        section_type="favorites",
        defaults={
            "title": "موردعلاقه‌ها",
            "selection_method": "most_favorited",
            "product_limit": 6,
            "sort_order": 55,
            "button_text": "مشاهده علاقه‌مندی‌ها",
            "destination": "/products/?sort=most_liked",
            "is_active": True,
        },
    )


def reverse_seed(apps, schema_editor):
    # Keep rows and owner choices when rolling back; no customer data is removed.
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0003_productfavorite"),
        ("core", "0003_seed_homepage_sections"),
    ]

    operations = [
        migrations.AlterField(
            model_name="banner",
            name="link",
            field=models.CharField(default="/products/?sort=discount", max_length=300, validators=[core.models.validate_destination], verbose_name="لینک مقصد"),
        ),
        migrations.AlterField(
            model_name="banner",
            name="position",
            field=models.CharField(choices=[("promo", "بنر مناسبتی صفحه اصلی")], default="promo", max_length=10, verbose_name="محل نمایش"),
        ),
        migrations.CreateModel(
            name="SiteAppearance",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("active_mode", models.CharField(choices=[
                    ("auto", "تغییر خودکار بر اساس مناسبت و فصل"),
                    ("classic", "ملویا کلاسیک"),
                    ("spring", "بهار"),
                    ("summer", "تابستان"),
                    ("autumn", "پاییز"),
                    ("winter", "زمستان"),
                    ("nowruz", "نوروز"),
                    ("halloween", "هالووین"),
                    ("black_friday", "بلک‌فرایدی"),
                ], default="auto", help_text="در حالت خودکار، سایت با توجه به تاریخ ایران حال‌وهوای فصل یا مناسبت را انتخاب می‌کند.", max_length=20, verbose_name="حالت فعال سایت")),
                ("campaign_enabled", models.BooleanField(default=True, verbose_name="بنر مناسبتی بالای صفحه اصلی نمایش داده شود")),
                ("campaign_title", models.CharField(blank=True, max_length=120, verbose_name="عنوان دلخواه بنر (اختیاری)")),
                ("campaign_subtitle", models.CharField(blank=True, max_length=240, verbose_name="متن دلخواه بنر (اختیاری)")),
                ("campaign_button_text", models.CharField(blank=True, max_length=40, verbose_name="متن دکمه بنر")),
                ("campaign_destination", models.CharField(blank=True, max_length=300, validators=[core.models.validate_destination], verbose_name="لینک دکمه بنر")),
            ],
            options={"verbose_name": "ظاهر مناسبتی سایت", "verbose_name_plural": "ظاهر مناسبتی سایت"},
        ),
        migrations.AlterField(
            model_name="homepagesection",
            name="section_type",
            field=models.CharField(choices=[
                ("sheglam", "محصولات شیگلم"),
                ("best_sellers", "پرفروش‌ترین محصولات"),
                ("picks", "منتخب ملویا"),
                ("wheel", "گردونه شانس"),
                ("top_rated", "ترندها"),
                ("most_discounted", "پرتخفیف‌ترین‌ها"),
                ("favorites", "موردعلاقه‌ها"),
                ("about", "درباره ملویا"),
            ], max_length=20, unique=True, verbose_name="نوع بخش"),
        ),
        migrations.AlterField(
            model_name="homepagesection",
            name="selection_method",
            field=models.CharField(choices=[
                ("none", "بدون انتخاب محصول"),
                ("brand", "بر اساس برند"),
                ("category", "بر اساس دسته‌بندی"),
                ("best_selling", "پرفروش‌ترین بر اساس فروش واقعی"),
                ("top_rated", "ترندها بر اساس نظرهای تأییدشده"),
                ("most_discounted", "بیشترین درصد تخفیف واقعی"),
                ("most_favorited", "بیشترین علاقه‌مندی ثبت‌شده"),
                ("manual", "انتخاب دستی محصولات"),
                ("collection", "بر اساس مجموعه محصولات"),
            ], default="none", max_length=20, verbose_name="روش انتخاب محصولات"),
        ),
        migrations.RunPython(seed_seasonal_homepage, reverse_seed),
    ]
