from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("orders", "0003_order_gateway_verify_attempted")]

    operations = [
        migrations.AddField(
            model_name="order",
            name="gateway_payment_token",
            field=models.CharField(blank=True, editable=False, max_length=200, verbose_name="توکن پرداخت اسنپ‌پی"),
        ),
    ]
