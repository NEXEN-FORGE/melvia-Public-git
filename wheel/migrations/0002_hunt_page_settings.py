from django.db import migrations, models


def seed_hunt(apps, schema_editor):
    HuntPage = apps.get_model("wheel", "HuntPage")
    pages = [
        ("home", "صفحه‌ی اصلی", "/"),
        ("shop", "فروشگاه", "/products/"),
        ("product", "صفحه‌ی یک محصول", "/products/لیپ-گلاس-کیکو-شماره-44/"),
        ("about", "درباره‌ی ما", "/pages/about/"),
        ("contact", "تماس با ما", "/support/new/"),
    ]
    for order, (key, label, url) in enumerate(pages):
        HuntPage.objects.get_or_create(key=key, defaults={"label": label, "url_path": url, "sort_order": order, "is_active": True})
    HuntSettings = apps.get_model("wheel", "HuntSettings")
    HuntSettings.objects.get_or_create(pk=1)


class Migration(migrations.Migration):
    dependencies = [("wheel", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="HuntPage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("key", models.SlugField(help_text="شناسه یکتا با حروف انگلیسی؛ برای صفحه‌های جدید یک شناسه تازه انتخاب کن.", max_length=24, unique=True, verbose_name="شناسه صفحه")),
                ("label", models.CharField(max_length=80, verbose_name="عنوان در فهرست بلیت‌ها")),
                ("url_path", models.CharField(help_text="آدرس داخلی با / شروع شود؛ مثل /products/", max_length=300, verbose_name="آدرس صفحه")),
                ("sort_order", models.PositiveSmallIntegerField(default=0, verbose_name="ترتیب نمایش")),
                ("is_active", models.BooleanField(default=True, verbose_name="فعال")),
            ],
            options={"ordering": ["sort_order", "id"], "verbose_name": "صفحه دارای بلیت مخفی", "verbose_name_plural": "صفحه‌های دارای بلیت مخفی"},
        ),
        migrations.CreateModel(
            name="HuntSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("panel_title", models.CharField(default="🎡 بلیت‌ها رو پیدا کن!", max_length=100, verbose_name="عنوان بخش بلیت‌یابی")),
                ("intro_text", models.CharField(default="تو هر بخش سایت یه بلیت کوچیک و کم‌رنگ قایم شده 🔎 پیداش کن و بزن روش. با ۵ بلیت، گردونه‌ی شانس باز می‌شه.", max_length=300, verbose_name="توضیح بلیت‌یابی")),
                ("sample_text", models.CharField(default="بلیت اینجوریه: یه 🎫 ریز و کم‌رنگ که جاش هر بار فرق می‌کنه. نشونش دادم تا بشناسی!", max_length=300, verbose_name="متن نمونه بلیت")),
                ("hint_button_text", models.CharField(default="💡 راهنمایی: بلیت این صفحه کجاست؟", max_length=120, verbose_name="متن دکمه راهنما")),
                ("hint_note", models.CharField(default="راهنما فقط یک‌بار برای هر مرورگر قابل استفاده است.", max_length=180, verbose_name="توضیح محدودیت راهنما")),
                ("checklist_title", models.CharField(default="بلیت‌های پیدا شده", max_length=80, verbose_name="عنوان فهرست بلیت‌ها")),
                ("wheel_preview_title", models.CharField(default="نمونه‌ی گردونه‌ی شانس", max_length=80, verbose_name="عنوان پیش‌نمایش گردونه")),
                ("wheel_preview_text", models.CharField(default="گردونه‌ی شانس (بعد از ۵ بلیت): تخفیف ۲ تا ۴٪، و یه خونه هم «پوچ»ه 😉 چرخش اول نمایشی و آزمایشی است و یک شانس واقعی بعد از آن داری.", max_length=300, verbose_name="توضیح پیش‌نمایش گردونه")),
                ("wheel_open_title", models.CharField(default="🎡 گردونه باز شد!", max_length=80, verbose_name="عنوان گردونه بازشده")),
                ("phone_placeholder", models.CharField(default="09123456789", max_length=80, verbose_name="متن راهنمای شماره موبایل")),
                ("spin_button_text", models.CharField(default="بچرخون", max_length=40, verbose_name="متن دکمه چرخش")),
                ("demo_result_title", models.CharField(default="چرخش آزمایشی: پوچ 😅", max_length=80, verbose_name="عنوان نتیجه نمایشی")),
                ("demo_result_text", models.CharField(default="این فقط یک چرخش نمایشی بود و جزو قرعه‌کشی واقعی نیست؛ حالا یک شانس واقعی داری!", max_length=300, verbose_name="توضیح نتیجه نمایشی")),
                ("second_chance_text", models.CharField(default="این بار شانس با شما یار نبود. از پیشنهادهای دیگر ملویا دیدن کنید.", max_length=240, verbose_name="توضیح شانس دوم")),
                ("celebration_sound_enabled", models.BooleanField(default=True, verbose_name="صدای جشن بعد از برد فعال باشد")),
            ],
            options={"verbose_name": "تنظیمات بلیت‌یابی و گردونه", "verbose_name_plural": "تنظیمات بلیت‌یابی و گردونه"},
        ),
        migrations.RunPython(seed_hunt, migrations.RunPython.noop),
    ]
