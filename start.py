"""راه‌انداز یک‌کلیکی ملویا برای ویندوز و اجرای محلی."""
from __future__ import annotations

import os
import shutil
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
VENV_PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, OSError):
    pass


def run(title: str, args: list[str], *, capture: bool = False) -> subprocess.CompletedProcess[str]:
    print(f"\n=== {title} ===", flush=True)
    result = subprocess.run(
        [sys.executable, *args],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=capture,
    )
    if result.returncode != 0:
        print(f"\nخطا در مرحلهٔ «{title}». متن خطا را بالاتر ببینید.", flush=True)
        raise SystemExit(result.returncode)
    return result


def ensure_secret_key(env_file: Path) -> None:
    """Create a persistent random key on first local run; never rotate an existing key."""
    env_override = os.environ.get("DJANGO_SECRET_KEY", "").strip()
    if env_override and env_override != "change-me-to-a-long-random-string":
        return
    text = env_file.read_text(encoding="utf-8") if env_file.exists() else ""
    lines = text.splitlines()
    found = False
    changed = False
    for index, line in enumerate(lines):
        if line.strip().startswith("DJANGO_SECRET_KEY="):
            found = True
            value = line.split("=", 1)[1].strip().strip('"').strip("'")
            if not value or value == "change-me-to-a-long-random-string":
                lines[index] = "DJANGO_SECRET_KEY=" + secrets.token_urlsafe(64)
                changed = True
            elif env_override == "change-me-to-a-long-random-string":
                os.environ["DJANGO_SECRET_KEY"] = value
            break
    if not found:
        lines.append("DJANGO_SECRET_KEY=" + secrets.token_urlsafe(64))
        changed = True
    if changed:
        new_text = "\n".join(lines).rstrip() + "\n"
        env_file.write_text(new_text, encoding="utf-8")
        for line in lines:
            if line.startswith("DJANGO_SECRET_KEY="):
                os.environ["DJANGO_SECRET_KEY"] = line.split("=", 1)[1].strip().strip('"').strip("'")
                break
        print("یک کلید محرمانهٔ تصادفی در .env ساخته شد؛ از این فایل بکاپ امن بگیر و آن را تغییر نده.", flush=True)


def ensure_project_venv() -> None:
    """Create/use the project's own virtual environment, not a global Python."""
    if not VENV_PYTHON.exists():
        print("محیط اجرای ملویا ساخته می‌شود...", flush=True)
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], cwd=ROOT, check=True)

    expected_prefix = VENV.resolve()
    current_prefix = Path(sys.prefix).resolve()
    if current_prefix != expected_prefix:
        result = subprocess.run(
            [str(VENV_PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]],
            cwd=ROOT,
        )
        raise SystemExit(result.returncode)


def main() -> None:
    os.chdir(ROOT)
    # This launcher is intended for local development only. Debug is opt-in
    # here, while public hosting stays safe even if DJANGO_DEBUG=True is stale.
    os.environ.setdefault("DJANGO_DEBUG", "True")
    os.environ.setdefault("MELVIA_ALLOW_DEBUG", "True")
    os.environ.setdefault("DJANGO_SSL_REDIRECT", "False")

    ensure_project_venv()

    run("۱) نصب/به‌روزرسانی کتابخانه‌های لازم", ["-m", "pip", "install", "-r", "requirements.txt"])

    env_file = ROOT / ".env"
    example_env = ROOT / ".env.example"
    if not env_file.exists() and example_env.exists():
        shutil.copy2(example_env, env_file)
    ensure_secret_key(env_file)

    run("۲) بررسی و ساخت migrationهای لازم", [
        "manage.py", "makemigrations", "core", "catalog", "orders", "accounts", "support", "wheel"
    ])
    run("۳) به‌روزرسانی دیتابیس", ["manage.py", "migrate", "--noinput"])
    run("۴) تنظیم دسته‌ها و جوایز اولیه", ["manage.py", "seed_initial"])
    run("۵) افزودن محصولات کاملاً نمایشی", ["manage.py", "seed_demo_data"])

    check = run(
        "۶) بررسی حساب مدیر",
        ["manage.py", "shell", "-c",
         "from django.contrib.auth import get_user_model; "
         "print('MELVIA_HAS_ADMIN=' + str(get_user_model().objects.filter(is_superuser=True).exists()))"],
        capture=True,
    )
    if "MELVIA_HAS_ADMIN=False" in (check.stdout or ""):
        print("\nهنوز حساب مدیر ساخته نشده است.")
        try:
            answer = input("الان حساب مدیر بسازم؟ (y/n): ").strip().lower()
        except EOFError:
            answer = "n"
        if answer in {"y", "yes"}:
            run("ساخت حساب مدیر", ["manage.py", "createsuperuser"])
    else:
        print("حساب مدیر موجود است؛ رمز و حساب قبلی دست‌نخورده می‌ماند.")

    print("\n=== ۷) اجرای سایت ===")
    print("سایت: http://127.0.0.1:8000/")
    print("پنل مدیریت: http://127.0.0.1:8000/dashboard/")
    print("برای بستن سرور، Ctrl + C را بزن.\n", flush=True)
    try:
        subprocess.run([sys.executable, "manage.py", "runserver", "127.0.0.1:8000"], cwd=ROOT)
    except KeyboardInterrupt:
        print("\nسرور ملویا بسته شد.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print(f"\nفرمان اجرا نشد (کد خطا: {exc.returncode}).")
        raise SystemExit(exc.returncode)
    except OSError as exc:
        print(f"\nخطای اجرای برنامه: {exc}")
        raise SystemExit(1)
