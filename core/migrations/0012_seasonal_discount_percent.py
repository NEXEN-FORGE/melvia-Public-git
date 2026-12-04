from django.db import migrations, models
from django.core.validators import MaxValueValidator


class Migration(migrations.Migration):
    dependencies = [("core", "0011_merge_20261116_1456")]

    operations = [
        migrations.AddField(
            model_name="siteappearance",
            name="seasonal_discount_percent",
            field=models.PositiveSmallIntegerField(
                default=2,
                help_text="این تخفیف روی همه محصولاتِ حالت‌های مناسبتی اعمال می‌شود؛ برای خاموش‌کردن مقدار ۰ را وارد کن. در حالت کلاسیک تخفیف مناسبتی اعمال نمی‌شود.",
                validators=[MaxValueValidator(50)],
                verbose_name="تخفیف سراسری مناسبت (درصد)",
            ),
        ),
    ]
