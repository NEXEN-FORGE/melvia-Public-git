from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("orders", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="order", name="gateway_authority",
            field=models.CharField(blank=True, db_index=True, max_length=100, verbose_name="شناسه پرداخت درگاه"),
        ),
        migrations.AddField(
            model_name="order", name="gateway_transaction_id",
            field=models.CharField(blank=True, max_length=80, null=True, unique=True, verbose_name="شناسه تراکنش اسنپ‌پی"),
        ),
        migrations.AddField(
            model_name="order", name="gateway_reference",
            field=models.CharField(blank=True, max_length=100, verbose_name="شماره مرجع پرداخت"),
        ),
        migrations.AddField(
            model_name="order", name="gateway_verified",
            field=models.BooleanField(default=False, verbose_name="تراکنش درگاه تأیید شده"),
        ),
        migrations.AddField(
            model_name="order", name="gateway_settled",
            field=models.BooleanField(default=False, verbose_name="تراکنش درگاه تسویه شده"),
        ),
        migrations.AlterField(
            model_name="order", name="payment_method",
            field=models.CharField(choices=[("cod", "پرداخت در محل"), ("card_to_card", "کارت‌به‌کارت"), ("zarinpal", "زرین‌پال"), ("snappay", "اسنپ‌پی"), ("pos_cash", "نقدی (حضوری)"), ("pos_card", "کارتخوان (حضوری)")], default="cod", max_length=14, verbose_name="روش پرداخت"),
        ),
    ]
