from django.db import migrations
from django.utils.text import slugify


def restore_store_categories(apps, schema_editor):
    Category = apps.get_model("catalog", "Category")
    manager = Category.objects.using(schema_editor.connection.alias)
    defaults = [
        ("آرایش لب", "lips", 1),
        ("ابزار آرایشی", "tools", 2),
        ("مراقبت پوست", "skin", 3),
        ("آرایش چشم", "eyes", 4),
        ("آرایش صورت", "face", 5),
        ("تابلو", "art", 6),
    ]

    for name, icon_key, order in defaults:
        category = manager.filter(name=name).first()
        if category is None:
            base_slug = slugify(name, allow_unicode=True) or f"category-{order}"
            slug, suffix = base_slug, 2
            while manager.filter(slug=slug).exists():
                slug = f"{base_slug}-{suffix}"
                suffix += 1
            manager.create(
                name=name, slug=slug, icon_key=icon_key, sort_order=order, is_active=True
            )
            continue

        updates = {}
        if not category.is_active:
            updates["is_active"] = True
        if category.icon_key != icon_key:
            updates["icon_key"] = icon_key
        if not category.sort_order:
            updates["sort_order"] = order
        if not category.slug:
            base_slug = slugify(name, allow_unicode=True) or f"category-{order}"
            slug, suffix = base_slug, 2
            while manager.exclude(pk=category.pk).filter(slug=slug).exists():
                slug = f"{base_slug}-{suffix}"
                suffix += 1
            updates["slug"] = slug
        if updates:
            manager.filter(pk=category.pk).update(**updates)


def noop_reverse(apps, schema_editor):
    # This migration restores public categories and intentionally does not hide them again.
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0005_replace_nails_category_with_paintings"),
        ("core", "0011_merge_20261116_1456"),
    ]

    operations = [migrations.RunPython(restore_store_categories, noop_reverse)]
