from django.db import migrations


def update_product_ticket_path(apps, schema_editor):
    HuntPage = apps.get_model("wheel", "HuntPage")
    HuntPage.objects.filter(key="product").update(url_path="/products/")


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0008_special_occasion_themes"),
        ("wheel", "0002_hunt_page_settings"),
    ]

    operations = [
        migrations.RunPython(update_product_ticket_path, migrations.RunPython.noop),
    ]
