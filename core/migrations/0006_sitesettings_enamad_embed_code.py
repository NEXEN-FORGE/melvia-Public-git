from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0005_integrationsettings_returns_policy")]

    operations = [
        migrations.AddField(
            model_name="sitesettings",
            name="enamad_embed_code",
            field=models.TextField(blank=True, help_text="کد رسمی دریافتی از پنل اینماد را اینجا قرار بده؛ فقط کد رسمی و مورداعتماد را وارد کن. در فوتر سایت نمایش داده می‌شود.", verbose_name="کد نمایش اینماد"),
        ),
    ]
