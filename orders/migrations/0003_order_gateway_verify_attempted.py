from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("orders", "0002_gateway_fields")]

    operations = [
        migrations.AddField(
            model_name="order",
            name="gateway_verify_attempted",
            field=models.BooleanField(default=False, verbose_name="درخواست Verify اسنپ‌پی ارسال شده"),
        ),
    ]
