from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0012_seasonal_discount_percent")]

    operations = [
        migrations.AddField(
            model_name="sitesettings",
            name="legal_business_name",
            field=models.CharField(
                blank=True,
                help_text="فقط نام واقعی شخص/کسب‌وکار مسئول را مطابق وضعیت قانونی و مدارک پذیرندگی وارد کنید؛ نام ساختگی وارد نکنید.",
                max_length=160,
                verbose_name="نام شخص یا کسب‌وکار پاسخ‌گو (مطابق مدارک پذیرندگی)",
            ),
        ),
        migrations.AddField(
            model_name="sitesettings",
            name="business_address",
            field=models.TextField(
                blank=True,
                help_text="نشانی کامل و واقعی محل فعالیت را وارد کنید؛ این نشانی در صفحه تماس با ما نمایش داده می‌شود.",
                verbose_name="نشانی واقعی محل فعالیت",
            ),
        ),
        migrations.AddField(
            model_name="sitesettings",
            name="business_postal_code",
            field=models.CharField(
                blank=True,
                help_text="کد پستی واقعی همان نشانی را وارد کنید.",
                max_length=10,
                verbose_name="کد پستی محل فعالیت",
            ),
        ),
        migrations.AddField(
            model_name="sitesettings",
            name="business_phone",
            field=models.CharField(
                blank=True,
                help_text="در صورت وجود، شماره ثابت قابل پاسخ‌گویی را وارد کنید.",
                max_length=40,
                verbose_name="تلفن ثابت محل فعالیت",
            ),
        ),
        migrations.AddField(
            model_name="sitesettings",
            name="support_hours",
            field=models.CharField(
                blank=True,
                help_text="فقط ساعت‌هایی را وارد کنید که واقعاً امکان پاسخ‌گویی دارید.",
                max_length=120,
                verbose_name="ساعات پاسخ‌گویی",
            ),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="support_phone",
            field=models.CharField(blank=True, max_length=40, verbose_name="تلفن پشتیبانی / همراه پاسخ‌گو"),
        ),
    ]
