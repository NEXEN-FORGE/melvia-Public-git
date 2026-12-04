from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0009_dynamic_product_ticket_fallback")]

    operations = [
        migrations.AddField(
            model_name="integrationsettings", name="recaptcha_enabled",
            field=models.BooleanField(default=False, verbose_name="فعال‌سازی Google reCAPTCHA"),
        ),
        migrations.AddField(
            model_name="integrationsettings", name="recaptcha_site_key",
            field=models.CharField(blank=True, max_length=255, verbose_name="Site key عمومی reCAPTCHA"),
        ),
        migrations.AddField(
            model_name="integrationsettings", name="recaptcha_secret_enc",
            field=models.TextField(blank=True, editable=False),
        ),
        migrations.AddField(
            model_name="integrationsettings", name="sms_provider",
            field=models.CharField(choices=[("mediana", "مدیانا (OTP و پیامک اطلاع‌رسانی)"), ("generic", "سرویس پیامک با API عمومی")], default="generic", max_length=12, verbose_name="سرویس‌دهنده پیامک"),
        ),
        migrations.AddField(
            model_name="integrationsettings", name="mediana_api_url",
            field=models.URLField(default="https://api.mediana.ir", verbose_name="آدرس API مدیانا"),
        ),
        migrations.AddField(
            model_name="integrationsettings", name="mediana_api_key_enc",
            field=models.TextField(blank=True, editable=False),
        ),
        migrations.AddField(
            model_name="integrationsettings", name="mediana_otp_pattern_code",
            field=models.CharField(blank=True, max_length=120, verbose_name="کد پترن OTP مدیانا"),
        ),
        migrations.AddField(
            model_name="integrationsettings", name="mediana_timeout",
            field=models.PositiveSmallIntegerField(default=8, verbose_name="مهلت اتصال مدیانا (ثانیه)"),
        ),
        migrations.AlterField(
            model_name="integrationsettings", name="sms_api_url",
            field=models.URLField(default="https://api.free-sms.ir/v1/send", verbose_name="آدرس API پیامک عمومی"),
        ),
    ]
