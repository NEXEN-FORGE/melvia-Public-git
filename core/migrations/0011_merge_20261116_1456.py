# Merge migration for the two independent core migration branches.
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0010_alter_siteappearance_seasonal_effects_enabled"),
        ("core", "0010_integration_dashboard_settings"),
    ]

    operations = []
