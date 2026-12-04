"""Create a downloadable, consistent backup of Melvia's code, DB and media."""
from __future__ import annotations

import hashlib
import os
import shutil
import sqlite3
import subprocess
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from django.utils import timezone


EXCLUDED_DIRS = {
    ".git", ".venv", "venv", "env", "__pycache__", "node_modules",
    ".pytest_cache", ".mypy_cache", ".ruff_cache",
}
EXCLUDED_FILES = {".env", ".env.local", ".env.production"}


def _inside(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def _zip_tree(archive: zipfile.ZipFile, folder: Path, arc_prefix: str,
              skip_paths: set[Path], skip_output_dir: Path) -> int:
    """Add a directory tree while omitting credentials, caches and old archives."""
    added = 0
    if not folder.exists() or not folder.is_dir():
        return added
    for current, dirs, files in os.walk(folder):
        current_path = Path(current)
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS
                   and not (current_path / d).resolve().is_relative_to(skip_output_dir)]
        for name in files:
            file_path = (current_path / name).resolve()
            if file_path in skip_paths or name in EXCLUDED_FILES or (name.startswith(".env.") and name != ".env.example"):
                continue
            if name.endswith((".pyc", ".pyo", ".log", ".tmp")):
                continue
            if _inside(file_path, skip_output_dir):
                continue
            try:
                relative = file_path.relative_to(folder.resolve())
            except ValueError:
                continue
            arcname = (Path(arc_prefix) / relative).as_posix() if arc_prefix else relative.as_posix()
            archive.write(file_path, arcname=arcname, compress_type=zipfile.ZIP_DEFLATED)
            added += 1
    return added


class Command(BaseCommand):
    help = "Create a full downloadable backup of Melvia (source, database snapshot and uploaded media)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--output-dir", default="",
            help="Optional backup directory. Default: /app/database/backups on Runflare.",
        )

    def handle(self, *args, **options):
        base_dir = Path(settings.BASE_DIR).resolve()
        default_output = base_dir / "database" / "backups"
        output_dir = Path(options["output_dir"]).expanduser().resolve() if options["output_dir"] else Path(
            os.environ.get("MELVIA_BACKUP_DIR", str(default_output))
        ).expanduser().resolve()
        output_dir.mkdir(parents=True, exist_ok=True)

        now = timezone.localtime() if settings.USE_TZ else datetime.now()
        stamp = now.strftime("%Y%m%d_%H%M%S_%f")
        archive_path = output_dir / f"melvia-full-backup_{stamp}.zip"
        connection = connections["default"]
        db_settings = connection.settings_dict
        engine = db_settings.get("ENGINE", "unknown")
        db_archive_name = ""
        skipped_db_path: set[Path] = set()

        with tempfile.TemporaryDirectory(prefix="melvia-backup-", dir=str(output_dir)) as temp_name:
            temp_dir = Path(temp_name)
            db_snapshot = None
            if engine.endswith("sqlite3"):
                raw_name = db_settings.get("NAME")
                if not raw_name or str(raw_name) == ":memory:":
                    raise CommandError("پایگاه داده SQLite پایدار پیدا نشد؛ مسیر دیتابیس را بررسی کن.")
                db_path = Path(raw_name).expanduser()
                if not db_path.is_absolute():
                    db_path = (base_dir / db_path).resolve()
                else:
                    db_path = db_path.resolve()
                if not db_path.is_file():
                    raise CommandError(f"فایل دیتابیس پیدا نشد: {db_path}")
                db_snapshot = temp_dir / "database_snapshot.sqlite3"
                source_db = target_db = None
                try:
                    source_db = sqlite3.connect(str(db_path), timeout=30)
                    target_db = sqlite3.connect(str(db_snapshot), timeout=30)
                    source_db.backup(target_db)
                except sqlite3.Error as exc:
                    raise CommandError(f"ساخت نسخه سازگار دیتابیس SQLite ناموفق بود: {exc}") from exc
                finally:
                    if target_db is not None:
                        target_db.close()
                    if source_db is not None:
                        source_db.close()
                skipped_db_path.update({
                    db_path,
                    Path(str(db_path) + "-wal").resolve(),
                    Path(str(db_path) + "-shm").resolve(),
                    Path(str(db_path) + "-journal").resolve(),
                })
                if _inside(db_path, base_dir):
                    db_archive_name = db_path.relative_to(base_dir).as_posix()
                else:
                    db_archive_name = "database_external/database.sqlite3"
            elif engine.endswith("postgresql"):
                pg_dump = shutil.which("pg_dump")
                if not pg_dump:
                    raise CommandError("این سرویس از PostgreSQL استفاده می‌کند اما ابزار pg_dump روی سرور نصب نیست؛ از Runflare نسخه پشتیبان دیتابیس بگیر.")
                dump_path = temp_dir / "postgres_database.dump"
                env = os.environ.copy()
                if db_settings.get("PASSWORD"):
                    env["PGPASSWORD"] = str(db_settings["PASSWORD"])
                for source_key, env_key in (("HOST", "PGHOST"), ("PORT", "PGPORT"), ("USER", "PGUSER"), ("NAME", "PGDATABASE")):
                    value = db_settings.get(source_key)
                    if value:
                        env[env_key] = str(value)
                pg_options = db_settings.get("OPTIONS", {}) or {}
                if pg_options.get("sslmode"):
                    env["PGSSLMODE"] = str(pg_options["sslmode"])
                result = subprocess.run(
                    [pg_dump, "--no-owner", "--no-acl", "--format=custom", "--file", str(dump_path)],
                    env=env, capture_output=True, text=True, timeout=300,
                )
                if result.returncode:
                    # Do not print the environment or credentials.
                    safe_error = (result.stderr or "pg_dump failed").strip()[-1200:]
                    raise CommandError(f"پشتیبان PostgreSQL ساخته نشد: {safe_error}")
                db_snapshot = dump_path
                db_archive_name = "database/postgres_database.dump"
            else:
                raise CommandError(f"نوع دیتابیس برای بکاپ خودکار پشتیبانی نشده است: {engine}")

            media_root = Path(settings.MEDIA_ROOT).expanduser().resolve()
            manifest = [
                "MELVIA FULL BACKUP",
                f"Created (Asia/Tehran): {now.isoformat()}",
                f"Application root: {base_dir}",
                f"Database engine: {engine}",
                f"Database snapshot in archive: {db_archive_name}",
                f"Media root on source: {media_root}",
                "Uploaded media files inside MEDIA_ROOT are included.",
                "Runtime .env files and secret values are intentionally excluded.",
                "Keep this backup private: it contains customer/order database records.",
            ]

            try:
                with zipfile.ZipFile(archive_path, "w", allowZip64=True) as archive:
                    _zip_tree(archive, base_dir, "app", skipped_db_path, output_dir)
                    if db_snapshot and db_archive_name:
                        archive.write(db_snapshot, arcname=db_archive_name, compress_type=zipfile.ZIP_DEFLATED)
                    if media_root.exists() and not _inside(media_root, base_dir):
                        _zip_tree(archive, media_root, "media_external", set(), output_dir)
                    archive.writestr("BACKUP_MANIFEST.txt", "\n".join(manifest) + "\n")
            except Exception as exc:
                archive_path.unlink(missing_ok=True)
                raise CommandError(f"ساخت فایل ZIP پشتیبان ناموفق بود: {exc}") from exc

        digest = hashlib.sha256()
        with archive_path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)

        size_mb = archive_path.stat().st_size / (1024 * 1024)
        self.stdout.write(self.style.SUCCESS("پشتیبان ملویا با موفقیت ساخته شد."))
        self.stdout.write(f"FILE: {archive_path}")
        self.stdout.write(f"SIZE: {size_mb:.2f} MB")
        self.stdout.write(f"SHA256: {digest.hexdigest()}")
        self.stdout.write("برای ذخیره روی کامپیوتر، همین فایل را از دکمه «دانلود آخرین بکاپ» در پنل مدیر اصلی دریافت کن.")
