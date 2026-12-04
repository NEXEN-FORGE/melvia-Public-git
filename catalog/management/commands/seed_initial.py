from django.core.management.base import BaseCommand

from catalog.constants import INITIAL_CATEGORIES, is_forbidden_category
from catalog.models import Category
from decimal import Decimal

from core.models import SiteSettings
from wheel.models import Prize

# (percent, weight): lower discounts are more likely. The empty prize is also forced as the first spin.
DEFAULT_PERCENTS = [("2", 20), ("2.25", 18), ("2.5", 16), ("2.75", 14), ("3", 10), ("3.25", 8), ("3.5", 6), ("3.75", 4), ("4", 2)]
COLORS = ["#603526", "#C69A68", "#7A2E2E", "#8F9A82", "#A8643C", "#4A2218", "#B76E79", "#6B4A3A", "#D6AE7B"]
_FA = str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫")


class Command(BaseCommand):
    help = "Creates the allowed initial categories and the settings row. Safe to run repeatedly."

    def handle(self, *args, **options):
        cfg = SiteSettings.load()
        if not cfg.popup_defaults_applied:  # one-time: older databases had an empty, disabled popup
            if not cfg.popup_heading and not cfg.popup_text:
                d = {f.name: f.default for f in SiteSettings._meta.fields if f.name.startswith("popup_") and f.has_default()}
                for name in ("popup_enabled", "popup_heading", "popup_text", "popup_delay_seconds", "popup_button_text", "popup_destination"):
                    setattr(cfg, name, d[name])
            cfg.popup_defaults_applied = True
            cfg.save()
        for order, (name, key) in enumerate(INITIAL_CATEGORIES, start=1):
            obj, created = Category.objects.get_or_create(
                name=name,
                defaults={"icon_key": key, "sort_order": order, "is_active": True},
            )
            # Repeated deploys must repair a previously hidden category and keep
            # the six storefront circles in the agreed order. Preserve uploaded
            # category artwork and slugs; only maintain these public metadata fields.
            changed = []
            if not obj.is_active:
                obj.is_active = True
                changed.append("is_active")
            if obj.icon_key != key:
                obj.icon_key = key
                changed.append("icon_key")
            if obj.sort_order != order:
                obj.sort_order = order
                changed.append("sort_order")
            if changed:
                obj.save(update_fields=changed)
            label = "created: " if created else ("repaired: " if changed else "exists:  ")
            self.stdout.write(label + name)
        if not Prize.objects.exists():
            for i, (pct, weight) in enumerate(DEFAULT_PERCENTS):
                Prize.objects.create(label=f"{pct}٪".translate(_FA), kind=Prize.PERCENT, value=Decimal(pct), weight=weight,
                                     valid_days=14, color=COLORS[i % len(COLORS)])
            Prize.objects.create(label="پوچ", kind=Prize.NONE, weight=12, color="#4d4d4d")
            self.stdout.write("created default wheel prizes (2%..4% step 0.25 + empty)")
        removed = [c for c in Category.objects.all() if is_forbidden_category(c.name)]
        for c in removed:
            self.stdout.write(self.style.WARNING(f"forbidden category found (delete it in admin): {c.name}"))
        self.stdout.write(self.style.SUCCESS("done"))
