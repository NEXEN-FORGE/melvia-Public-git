# Configurable payment, SMS, carrier integrations; all secret fields hold ciphertext.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0004_seasonal_appearance_and_homepage_sections")]

    operations = [
        migrations.AddField(
            model_name="sitesettings", name="returns_policy",
            field=models.TextField(blank=True, default="در صورت وجود مشکل در سفارش، از طریق پشتیبانی با شماره سفارش با ما تماس بگیرید.", help_text="متن این بخش در صفحه عمومی شرایط بازگشت کالا نمایش داده می‌شود.", verbose_name="متن شرایط بازگشت کالا"),
        ),
        migrations.CreateModel(
            name="IntegrationSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("zarinpal_enabled", models.BooleanField(default=False, verbose_name="فعال‌سازی زرین‌پال")),
                ("zarinpal_sandbox", models.BooleanField(default=True, verbose_name="محیط آزمایشی زرین‌پال")),
                ("zarinpal_merchant_enc", models.TextField(blank=True, editable=False)),
                ("snappay_enabled", models.BooleanField(default=False, verbose_name="فعال‌سازی اسنپ‌پی")),
                ("snappay_base_url", models.URLField(blank=True, default="https://staging-api.snapppay.ir", verbose_name="آدرس API اسنپ‌پی")),
                ("snappay_client_id_enc", models.TextField(blank=True, editable=False)),
                ("snappay_client_secret_enc", models.TextField(blank=True, editable=False)),
                ("snappay_username_enc", models.TextField(blank=True, editable=False)),
                ("snappay_password_enc", models.TextField(blank=True, editable=False)),
                ("sms_enabled", models.BooleanField(default=False, verbose_name="فعال‌سازی پیامک")),
                ("sms_order_notifications", models.BooleanField(default=True, verbose_name="ارسال پیامک ثبت سفارش")),
                ("sms_api_url", models.URLField(default="https://api.free-sms.ir/v1/send", verbose_name="آدرس API پیامک")),
                ("sms_sender_line", models.CharField(blank=True, max_length=40, verbose_name="خط خدماتی / شماره ارسال‌کننده")),
                ("sms_api_key_enc", models.TextField(blank=True, editable=False)),
                ("sms_timeout", models.PositiveSmallIntegerField(default=6, verbose_name="مهلت اتصال پیامک (ثانیه)")),
                ("shipping_api_enabled", models.BooleanField(default=False, verbose_name="فعال‌سازی API شرکت حمل")),
                ("shipping_carrier_name", models.CharField(default="شرکت حمل", max_length=60, verbose_name="نام شرکت حمل متصل")),
                ("shipping_api_url", models.URLField(blank=True, verbose_name="آدرس کامل API ثبت مرسوله")),
                ("shipping_auth_header", models.CharField(default="Authorization", max_length=80, verbose_name="نام هدر احراز هویت")),
                ("shipping_auth_prefix", models.CharField(default="Bearer ", max_length=40, verbose_name="پیشوند توکن")),
                ("shipping_api_token_enc", models.TextField(blank=True, editable=False)),
                ("shipping_http_method", models.CharField(choices=[("POST", "POST"), ("PUT", "PUT")], default="POST", max_length=4, verbose_name="روش درخواست")),
                ("shipping_tracking_path", models.CharField(default="data.trackingCode", max_length=120, verbose_name="مسیر کد رهگیری در پاسخ JSON")),
                ("shipping_payload_template", models.TextField(default='{"order_id":"{tracking_code}","name":"{full_name}","mobile":"{phone}","province":"{province}","city":"{city}","address":"{address}","postal_code":"{postal_code}","amount":"{total}","items":"{items}"}', help_text="متغیرها: {tracking_code}, {full_name}, {phone}, {province}, {city}, {address}, {postal_code}, {total}, {items}", verbose_name="قالب JSON درخواست ارسال")),
                ("shipping_timeout", models.PositiveSmallIntegerField(default=12, verbose_name="مهلت اتصال شرکت حمل (ثانیه)")),
            ],
            options={"verbose_name": "تنظیمات اتصال سرویس‌ها", "verbose_name_plural": "تنظیمات اتصال سرویس‌ها"},
        ),
    ]
