"""Environment-specific settings; production refuses development defaults."""

import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parents[2]
APP_ENV = os.getenv("APP_ENV", "dev")
if APP_ENV not in {"dev", "test", "prod"}:
    raise ImproperlyConfigured("APP_ENV must be dev, test, or prod")

DEBUG = APP_ENV == "dev"
SECRET_KEY = os.getenv("SECRET_KEY", "local-development-only-insecure-key")
if APP_ENV == "prod" and (
    SECRET_KEY == "local-development-only-insecure-key"
    or len(SECRET_KEY) < 50
    or not os.getenv("DATABASE_URL")
    or not os.getenv("ALLOWED_HOSTS")
    or os.getenv("ACCESS_MODE") not in {"gateway", "vpn"}
    or not os.getenv("PRIVATE_STORAGE_BUCKET")
):
    raise ImproperlyConfigured("Production security and storage settings are incomplete")

ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost,testserver").split(",")
CSRF_TRUSTED_ORIGINS = [v for v in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",") if v]
TIME_ZONE = "Asia/Bangkok"
USE_TZ = True
LANGUAGE_CODE = "th"
USE_I18N = True

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "app.employees",
    "app.masterdata",
    "app.imports",
    "app.validation",
    "app.reviews",
    "app.reports",
    "app.audit",
    "app.cause_patterns",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "app.config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "app" / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.debug",
        "django.template.context_processors.request",
        "django.contrib.messages.context_processors.messages",
        "app.employees.context_processors.current_operator",
    ]},
}]
WSGI_APPLICATION = "app.config.wsgi.application"
DATABASES = {"default": dj_database_url.config(
    default="postgresql://srtcheck_dev@127.0.0.1:55432/srtcheck_report_dev",
    conn_max_age=0,
)}
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "app" / "static"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = APP_ENV == "prod"
CSRF_COOKIE_SECURE = APP_ENV == "prod"
SECURE_SSL_REDIRECT = APP_ENV == "prod"
SECURE_HSTS_SECONDS = 31536000 if APP_ENV == "prod" else 0
X_FRAME_OPTIONS = "DENY"

MOCK_SHEETS = APP_ENV != "prod" and os.getenv("MOCK_SHEETS", "1") == "1"
if APP_ENV == "prod" and os.getenv("MOCK_SHEETS") == "1":
    raise ImproperlyConfigured("Mock Sheets cannot be enabled in production")

# Server-side only. No key or provider configuration is accepted from the browser.
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
PID_TRANSLATION_MODEL = os.getenv("PID_TRANSLATION_MODEL", "gpt-5.4-mini-2026-03-17")
