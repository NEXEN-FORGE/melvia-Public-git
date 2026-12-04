from django.db import migrations
from django.utils.text import slugify


CATEGORIES = (
    ("آرایش لب", "lips", 1),
    ("ابزار آرایشی", "tools", 2),
    ("مراقبت پوست", "skin", 3),
    ("آرایش چشم", "eyes", 4),
    ("آرایش صورت", "face", 5),
    ("تابلو", "art", 6),
)


def normalize_categories(apps, schema_editor):
    Category = apps.get_model("catalog", "Category")
    manager = Category.objects.using(schema_editor.connection.alias)

    for name, icon_key, order in CATEGORIES:
        category = manager.filter(name=name).first()
        if category is None:
            base_slug = slugify(name, allow_unicode=True) or f"category-{order}"
            slug, suffix = base_slug, 2
            while manager.filter(slug=slug).exists():
                slug = f"{base_slug}-{suffix}"
                suffix += 1
            manager.create(
                name=name, slug=slug, icon_key=icon_key,
                sort_order=order, is_active=True,
            )
            continue

        # Do not alter image, slug, products, or order history. Only restore
        # the six approved public categories and their deterministic ordering.
        manager.filter(pk=category.pk).update(
            icon_key=icon_key, sort_order=order, is_active=True
        )

    # Keep the retired nail category and its historical product/order links;
    # it must not reappear in public category navigation.
    manager.filter(name="محصولات ناخن").update(is_active=False)


def noop_reverse(apps, schema_editor):
    # Intentionally non-destructive: category visibility is not rolled back.
    pass


class Migration(migrations.Migration):
    dependencies = [("catalog", "0006_restore_existing_categories")]

    operations = [migrations.RunPython(normalize_categories, noop_reverse)]
