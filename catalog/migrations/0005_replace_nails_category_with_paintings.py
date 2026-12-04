from django.db import migrations, models


def add_paintings_category(apps, schema_editor):
    Category = apps.get_model("catalog", "Category")
    old = Category.objects.filter(name="محصولات ناخن").first()
    board = Category.objects.filter(name="تابلو").first()

    if board is None:
        next_order = old.sort_order if old else (Category.objects.order_by("-sort_order").values_list("sort_order", flat=True).first() or 0) + 1
        Category.objects.create(
            name="تابلو", slug="tablo", icon_key="art", sort_order=next_order, is_active=True
        )
    else:
        Category.objects.filter(pk=board.pk).update(
            icon_key="art", is_active=True, slug=board.slug or "tablo"
        )

    # Keep the former nail category and its product records intact, but remove it
    # from public category navigation as requested. Managers can still reassign
    # any legacy items without losing historical product/order relationships.
    if old:
        Category.objects.filter(pk=old.pk).update(is_active=False)
        # Keep legacy items and their order references in the database, but hide
        # products in the retired category from the public storefront.
        Product = apps.get_model("catalog", "Product")
        Product.objects.filter(category_id=old.pk).exclude(status="draft").update(status="draft")


def reverse_noop(apps, schema_editor):
    # The category is intentionally retained so a rollback never deletes products.
    pass


class Migration(migrations.Migration):
    dependencies = [("catalog", "0004_product_gallery_and_variant_finish")]

    operations = [
        migrations.AlterField(
            model_name="category",
            name="icon_key",
            field=models.CharField(
                blank=True,
                help_text="lips, tools, skin, eyes, face, art",
                max_length=20,
                verbose_name="کلید آیکن",
            ),
        ),
        migrations.RunPython(add_paintings_category, reverse_noop),
    ]
