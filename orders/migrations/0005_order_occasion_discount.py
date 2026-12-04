from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("orders", "0004_order_gateway_payment_token")]

    operations = [
        migrations.AddField(
            model_name="order",
            name="occasion_discount",
            field=models.PositiveIntegerField(default=0, verbose_name="تخفیف مناسبتی"),
        ),
    ]
