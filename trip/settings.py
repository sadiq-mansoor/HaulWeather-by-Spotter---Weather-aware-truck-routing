import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.getenv("DJANGO_DEBUG") == "1"
# A per-process random key breaks multi-worker CSRF in production, so stable
# deployments must provide one; only local development may generate one.
SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG or os.getenv("ALLOW_MISSING_SECRET_KEY") == "1":
        from django.core.management.utils import get_random_secret_key

        SECRET_KEY = get_random_secret_key()
    else:
        raise ImproperlyConfigured(
            "SECRET_KEY is required in production. Set a stable random value."
        )
# Production is an explicit signal, not the absence of debug: containers and
# CI run without a TLS proxy, so SSL redirect must be opted into.
IS_VERCEL = bool(os.getenv("VERCEL"))
IS_PRODUCTION = (
    os.getenv("PRODUCTION") == "1" or bool(os.getenv("RENDER_EXTERNAL_HOSTNAME")) or IS_VERCEL
)
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"] + [
    host.strip()
    for host in os.getenv("ALLOWED_HOSTS", os.getenv("RENDER_EXTERNAL_HOSTNAME", "")).split(",")
    if host.strip()
]
if IS_VERCEL:
    ALLOWED_HOSTS.extend([".vercel.app", os.getenv("VERCEL_URL", "")])
ALLOWED_HOSTS = [host for host in ALLOWED_HOSTS if host]
ROOT_URLCONF = "trip.urls"
WSGI_APPLICATION = "trip.wsgi.application"
INSTALLED_APPS = ["django.contrib.staticfiles", "trip"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "trip.middleware.RateLimitMiddleware",
    "trip.requestlog.RequestLogMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
USE_TZ = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
CSRF_COOKIE_SECURE = IS_PRODUCTION
if IS_PRODUCTION:
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SESSION_COOKIE_SECURE = True
# Hard cap on POST body size, enforced before the body is read.
MAX_BODY_BYTES = 8192
# Per-IP request limits (window seconds, max requests per window).
RATE_LIMIT_WINDOW = 60
RATE_LIMIT_MAX = 30
# Anonymization salt for rate-limit keys; rotated periodically in production.
RATE_LIMIT_SALT = os.getenv("RATE_LIMIT_SALT", SECRET_KEY)
WHITENOISE_ROOT = BASE_DIR / "frontend" / "dist"
WHITENOISE_INDEX_FOLDERS = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "frontend" / "dist"]
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "trip.logging_.JSONFormatter",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        "trip": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}

CACHES = {
    name: {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": name,
        "OPTIONS": {"MAX_ENTRIES": limit},
    }
    for name, limit in (("default", 100), ("weather", 1600))
}
CSRF_TRUSTED_ORIGINS = [s for s in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",") if s]
