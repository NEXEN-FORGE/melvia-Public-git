"""MELVIA settings. All secrets / environment-specific values come from env vars (.env)."""
import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env(BASE_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def env_list(name: str, default: str = "") -> list[str]:
    return [x.strip() for x in os.environ.get(name, default).split(",") if x.strip()]


TESTING = "test" in sys.argv
# Debug is deliberately opt-in twice. A stale DJANGO_DEBUG=True on a hosting
# provider must not expose Django's detailed error pages to the public internet.
# The local start.py launcher sets MELVIA_ALLOW_DEBUG=True for local development.
DEBUG = env_bool("DJANGO_DEBUG", False) and env_bool("MELVIA_ALLOW_DEBUG", False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG or TESTING:
        SECRET_KEY = "insecure-dev-key-only-for-local-use"
    else:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY is not set (see .env.example).")

ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1",
)
if TESTING and "testserver" not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append("testserver")

CSRF_TRUSTED_ORIGINS = env_list(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "http://localhost:8000,http://127.0.0.1:8000",
)
TRUST_PROXY = env_bool("DJANGO_TRUST_PROXY", False)
BLOCKED_CLIENT_IPS = set(env_list("DJANGO_BLOCKED_IPS"))
HTTP_RATE_LIMIT = max(60, int(os.environ.get("HTTP_RATE_LIMIT", "240")))
HTTP_RATE_WINDOW_SECONDS = max(10, int(os.environ.get("HTTP_RATE_WINDOW_SECONDS", "60")))
FONTS_CDN = env_bool("FONTS_CDN", False)
# Google reCAPTCHA v2 checkbox ("I'm not a robot").
RECAPTCHA_SITE_KEY = os.environ.get("RECAPTCHA_SITE_KEY", "").strip()
RECAPTCHA_SECRET_KEY = os.environ.get("RECAPTCHA_SECRET_KEY", "").strip()
# If either key has been supplied, the verifier is active; a half-configured pair fails closed.
RECAPTCHA_ENABLED_ENV_SET = "RECAPTCHA_ENABLED" in os.environ
RECAPTCHA_ENABLED = env_bool("RECAPTCHA_ENABLED", bool(RECAPTCHA_SITE_KEY or RECAPTCHA_SECRET_KEY))
# In production, phone verification is on by default. Local development and
# automated tests can keep it off unless explicitly enabled.
PHONE_OTP_REQUIRED = env_bool("PHONE_OTP_REQUIRED", not (DEBUG or TESTING))
WELCOME_GAME_GATE_ENABLED = env_bool("WELCOME_GAME_GATE_ENABLED", not DEBUG)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    "core",
    "accounts",
    "catalog",
    "orders",
    "support",
    "wheel",
    "dashboard",
]

MIDDLEWARE = ["django.middleware.security.SecurityMiddleware"]
try:  # whitenoise is optional in development
    import whitenoise  # noqa: F401
    MIDDLEWARE.append("whitenoise.middleware.WhiteNoiseMiddleware")
    _HAS_WHITENOISE = True
except ImportError:  # pragma: no cover
    _HAS_WHITENOISE = False
MIDDLEWARE += [
    "core.middleware.BasicFloodProtectionMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "core.middleware.WelcomeGameGateMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.site",
            ],
        },
    },
]

if os.environ.get("DB_NAME"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ["DB_NAME"],
            "USER": os.environ.get("DB_USER", ""),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "localhost"),
            "PORT": os.environ.get("DB_PORT", "5432"),
            "CONN_MAX_AGE": int(os.environ.get("DB_CONN_MAX_AGE", "60")),
            "CONN_HEALTH_CHECKS": True,
            "OPTIONS": {"connect_timeout": 5},
        }
    }
else:
    # Use the Runflare persistent volume when SQLITE_PATH is configured.
    # For local development, keep the database beside manage.py.
    sqlite_path = os.environ.get("SQLITE_PATH", "").strip()
    sqlite_name = Path(sqlite_path) if sqlite_path else (BASE_DIR / "db.sqlite3")
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": sqlite_name,
            "OPTIONS": {"timeout": 20},
        }
    }

if os.environ.get("REDIS_URL"):
    CACHES = {"default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": os.environ["REDIS_URL"],
        "TIMEOUT": 300,
        "KEY_PREFIX": "melvia",
    }}
elif DEBUG or TESTING:
    # Local development/tests use an in-process cache for convenience.
    CACHES = {"default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "melvia-local-only",
        "TIMEOUT": 300,
    }}
else:
    # Production may run several Gunicorn workers. A database cache keeps OTP
    # challenges and rate limits shared even when Redis is not configured.
    # Create the table during the release step with: createcachetable melvia_cache
    CACHES = {"default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "melvia_cache",
        "TIMEOUT": 300,
    }}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fa"
TIME_ZONE = "Asia/Tehran"
USE_I18N = True
USE_TZ = True

# Runflare's managed Nginx serves /public/ from /app/public/.
# Keep collectstatic output under that served directory to avoid /static/ 404s.
STATIC_URL = "/public/static/"
STATIC_ROOT = BASE_DIR / "public" / "static"
WHITENOISE_MAX_AGE = 31536000
WHITENOISE_MANIFEST_STRICT = False
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
# Keep the default local path, but allow Runflare to place uploads on a persistent volume.
# If MEDIA_ROOT is moved, Nginx's /media/ alias must point to the same directory.
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", str(BASE_DIR / "media"))).expanduser()
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        if (_HAS_WHITENOISE and not DEBUG and not TESTING)
        else "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:profile"
LOGOUT_REDIRECT_URL = "core:home"

SESSION_ENGINE = "django.contrib.sessions.backends.cached_db"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 7  # maximum remembered customer session: one week
SESSION_COOKIE_HTTPONLY = True  # JavaScript cannot read the authenticated session cookie.
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True  # CSRF token is rendered into forms; storefront JS does not read cookies.
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

if TRUST_PROXY:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

if not DEBUG and not TESTING:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "DENY"
