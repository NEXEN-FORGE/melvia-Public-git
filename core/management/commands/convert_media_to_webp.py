from django.apps import apps
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import models, transaction

from core.imaging import convert_to_webp


class Command(BaseCommand):
    help = "Convert existing uploaded model images to optimized WebP without changing their records."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Only report which images would be converted.")
        parser.add_argument("--limit", type=int, default=0, help="Maximum number of images to convert; 0 means all.")
        parser.add_argument("--force", action="store_true", help="Re-encode existing WebP files too.")

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        limit = options["limit"]
        force = options["force"]
        if limit < 0:
            raise CommandError("--limit must be zero or a positive integer")

        scanned = converted = skipped = failed = 0
        for model in apps.get_models():
            for field in model._meta.get_fields():
                if not isinstance(field, models.ImageField) or not getattr(field, "concrete", False):
                    continue
                manager = model._base_manager
                queryset = manager.exclude(**{field.name: ""}).exclude(**{f"{field.name}__isnull": True})
                db_alias = manager.db
                for obj in queryset.iterator(chunk_size=100):
                    image_file = getattr(obj, field.name, None)
                    if not image_file or not image_file.name:
                        continue
                    scanned += 1
                    old_name = image_file.name
                    if old_name.lower().endswith(".webp") and not force:
                        skipped += 1
                        continue
                    if limit and converted >= limit:
                        self.stdout.write(self.style.WARNING(
                            f"Stopped at --limit={limit}; scanned={scanned}, converted={converted}, skipped={skipped}, failed={failed}"
                        ))
                        return

                    storage = image_file.storage
                    try:
                        with storage.open(old_name, "rb") as source:
                            max_size = getattr(field, "max_size", 1600)
                            quality = getattr(field, "quality", 82)
                            webp_bytes = convert_to_webp(source, max_size=max_size, quality=quality)
                        new_name = old_name.rsplit(".", 1)[0] + ".webp"
                        if dry_run:
                            converted += 1
                            self.stdout.write(f"WOULD CONVERT {model._meta.label}.{field.name}: {old_name} -> {new_name}")
                            continue

                        stored_name = storage.save(new_name, ContentFile(webp_bytes))
                        try:
                            with transaction.atomic(using=db_alias):
                                updated = manager.using(db_alias).filter(pk=obj.pk).update(**{field.attname: stored_name})
                                if updated != 1:
                                    raise RuntimeError("record disappeared before image field update")
                        except Exception:
                            # Do not leave an unreferenced new file if the DB update fails.
                            if stored_name != old_name:
                                storage.delete(stored_name)
                            raise
                        if old_name != stored_name:
                            storage.delete(old_name)
                        converted += 1
                        self.stdout.write(self.style.SUCCESS(
                            f"CONVERTED {model._meta.label}.{field.name}: {old_name} -> {stored_name}"
                        ))
                    except Exception as exc:
                        failed += 1
                        self.stderr.write(self.style.ERROR(
                            f"FAILED {model._meta.label}.{field.name} pk={obj.pk} file={old_name}: {exc.__class__.__name__}"
                        ))

        summary = f"scanned={scanned}, converted={converted}, skipped={skipped}, failed={failed}"
        if failed:
            self.stdout.write(self.style.WARNING(summary))
            raise CommandError("Some images could not be converted; originals were kept. " + summary)
        self.stdout.write(self.style.SUCCESS(summary))
