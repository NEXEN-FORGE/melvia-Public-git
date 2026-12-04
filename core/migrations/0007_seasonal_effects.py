from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0006_sitesettings_enamad_embed_code")]

    operations = [
        migrations.AddField(
            model_name="siteappearance",
            name="seasonal_effects_enabled",
            field=models.BooleanField(default=True, help_text="برگ پاییزی، شکوفه بهاری، نور تابستانی یا دانه برف زمستانی؛ با رعایت کاهش حرکت مرورگر.", verbose_name="افکت‌های متحرک فصل‌ها فعال باشد"),
        ),
    ]
