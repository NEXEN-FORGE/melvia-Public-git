from django.db import migrations


def seed_homepage(apps, schema_editor):
    Brand = apps.get_model("catalog", "Brand")
    Category = apps.get_model("catalog", "Category")
    Product = apps.get_model("catalog", "Product")
    HomepageSection = apps.get_model("core", "HomepageSection")

    brand = Brand.objects.filter(english_name__iexact="SHEGLAM").first()
    if brand is None:
        brand = Brand.objects.filter(slug="sheglam").first()
    if brand is None:
        brand = Brand.objects.filter(name="شیگلم").first()
    if brand is None:
        brand = Brand.objects.create(
            name="شیگلم", english_name="SHEGLAM", slug="sheglam",
            description="برند نمونه برای دسته محصولات شیگلم؛ اطلاعات و محصولات را پیش از انتشار بررسی کنید.",
            is_active=True, sort_order=0,
        )
    else:
        changed = []
        if not brand.english_name:
            brand.english_name = "SHEGLAM"
            changed.append("english_name")
        if not brand.slug:
            brand.slug = "sheglam"
            changed.append("slug")
        if changed:
            brand.save(update_fields=changed)

    category = Category.objects.filter(name="آرایش لب").first()
    if category is None:
        slug = "آرایش-لب"
        if Category.objects.filter(slug=slug).exists():
            slug = "arayesh-lab-sheglam"
        category = Category.objects.create(name="آرایش لب", slug=slug, icon_key="lips", is_active=True)

    for index in range(1, 7):
        sku = f"SHEGLAM-DEMO-{index:02d}"
        if not Product.objects.filter(sku=sku).exists():
            Product.objects.create(
                name=f"نمونه {index} - محصول شیگلم (پیش‌نویس)",
                slug=f"sheglam-demo-{index:02d}",
                sku=sku,
                category=category,
                brand=brand,
                description="این محصول صرفاً نمونه نمایشی است. نام، تصویر، توضیحات، قیمت و موجودی را بررسی و تکمیل کنید؛ سپس منتشر کنید.",
                price=0,
                stock=0,
                status="draft",
                is_featured=False,
                homepage_order=index,
            )

    defaults = [
        {
            "section_type": "sheglam", "title": "محصولات شیگلم", "selection_method": "brand",
            "brand": brand, "product_limit": 6, "sort_order": 10,
            "button_text": "مشاهده همه محصولات", "destination": "",
        },
        {
            "section_type": "best_sellers", "title": "پرفروش‌ترین محصولات", "selection_method": "best_selling",
            "product_limit": 6, "sort_order": 20, "button_text": "مشاهده همه پرفروش‌ها",
            "destination": "/products/?sort=popular",
        },
        {
            "section_type": "picks", "title": "منتخب ملویا", "selection_method": "manual",
            "product_limit": 6, "sort_order": 30, "button_text": "مشاهده محصولات",
            "destination": "/products/",
        },
        {
            "section_type": "wheel", "title": "گردونه شانس ملویا", "selection_method": "none",
            "product_limit": 6, "sort_order": 40, "button_text": "ورود به گردونه رایگان",
            "destination": "#huntbar",
            "description": "🎡 بلیت‌ها رو پیدا کن! تو هر بخش سایت یه بلیت کوچیک و کم‌رنگ قایم شده؛ با ۵ بلیت، گردونه‌ی شانس همین‌جا در گوشه صفحه باز می‌شه.",
        },
        {
            "section_type": "top_rated", "title": "بالاترین امتیازها", "selection_method": "top_rated",
            "product_limit": 6, "sort_order": 50, "button_text": "مشاهده محصولات برتر",
            "destination": "/products/?sort=rating",
        },
        {
            "section_type": "about", "title": "درباره ملویا", "selection_method": "none",
            "product_limit": 6, "sort_order": 60, "button_text": "بیشتر درباره ملویا",
            "destination": "/pages/about/",
            "description": "این متن نمونه است. معرفی برند، شیوه انتخاب محصولات و اطلاعات واقعی خدمات ملویا را از همین بخش در پنل مدیریت ویرایش کنید.",
        },
    ]
    for defaults_row in defaults:
        key = defaults_row.pop("section_type")
        HomepageSection.objects.get_or_create(section_type=key, defaults=defaults_row)


def reverse_seed(apps, schema_editor):
    # Keep administrator data and sample records if the migration is rolled back.
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0002_brand_collection_product_brand"),
        ("core", "0002_homepagesection"),
    ]

    operations = [migrations.RunPython(seed_homepage, reverse_seed)]
