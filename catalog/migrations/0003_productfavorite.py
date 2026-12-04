# Persist product likes so homepage favorites are ranked across visitors.
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0002_brand_collection_product_brand"),
    ]

    operations = [
        migrations.CreateModel(
            name="ProductFavorite",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("visitor_key", models.CharField(max_length=40, verbose_name="شناسه نشست بازدیدکننده")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="favorite_records", to="catalog.product", verbose_name="محصول")),
            ],
            options={
                "verbose_name": "علاقه‌مندی محصول",
                "verbose_name_plural": "علاقه‌مندی‌های محصولات",
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddConstraint(
            model_name="productfavorite",
            constraint=models.UniqueConstraint(fields=("product", "visitor_key"), name="one_favorite_per_visitor_product"),
        ),
    ]
