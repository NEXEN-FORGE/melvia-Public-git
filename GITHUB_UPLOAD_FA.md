# راهنمای انتشار نسخه نمایشی ملویا در GitHub

## پیش از انتشار

این نسخه برای نمونه‌کار و اجرای محلی است، نه انتشار سایت عملیاتی. دامنه و شناسه‌های محیط عملیاتی در این بسته قرار ندارند. فایل `.env.example` فقط الگوی تنظیمات است و کلیدهای محرمانه آن خالی‌اند؛ فایل `.env` واقعی نباید آپلود شود.

## ساخت مخزن

در GitHub یک مخزن خالی به نام `melvia-demo` بسازید. هنگام ساخت، README، `.gitignore` یا License جدید اضافه نکنید، چون فایل‌های لازم داخل پروژه هستند.

## آماده‌سازی ویندوز

ZIP را در پوشه‌ای مانند `D:\Melvia-GitHub-Demo` استخراج کنید. CMD را همان‌جا باز کنید؛ جایی که `manage.py` دیده می‌شود.

پیش از `git add`, اجرا کنید:

```cmd
git status --short
```

اگر فایل `.env`, `db.sqlite3`, پوشه‌های `media`, `database`, `backups`, `.venv`, فایل‌های `.pem` یا `.key` دیده شد، آن‌ها را وارد Git نکنید.

سپس:

```cmd
git init
git add .
git status
```

فهرست `git status` را دوباره بررسی کنید. اگر فایل حساس یا اطلاعات واقعی دیده می‌شود، قبل از commit متوقف شوید.

اگر فهرست امن بود:

```cmd
git commit -m "Initial MELVIA demo"
git branch -M main
git remote add origin https://github.com/NEXEN-FORGE/melvia-demo.git
git push -u origin main
```

اگر GitHub username شما متفاوت است، `NEXEN-FORGE` را با username واقعی خودتان عوض کنید.

## نکته مهم

`.gitignore` فقط فایل‌های جدید و untracked را نادیده می‌گیرد. اگر قبلاً فایلی را با `git add` وارد index کرده باشید، حذف از `.gitignore` به‌تنهایی آن را از stage خارج نمی‌کند. در این حالت قبل از commit از `git rm --cached` برای همان فایل/مسیر استفاده کنید، اما فایل محلی را حذف نکنید.
