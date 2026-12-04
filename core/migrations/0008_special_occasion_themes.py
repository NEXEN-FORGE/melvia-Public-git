from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0007_seasonal_effects"),
    ]

    operations = [
        migrations.AlterField(
            model_name="siteappearance",
            name="active_mode",
            field=models.CharField(
                choices=[
                    ("auto", "تغییر خودکار بر اساس مناسبت و فصل"),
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
                ],
                default="auto",
                help_text="در حالت خودکار، سایت با توجه به تاریخ ایران حال‌وهوای فصل یا مناسبت را انتخاب می‌کند.",
                max_length=20,
                verbose_name="حالت فعال سایت",
            ),
        ),
    ]
