"""
Django settings for the Customer Value Intelligence backend.

All secrets and environment-specific values come from environment variables
(loaded from the repo-root .env file in development).
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
# BASE_DIR  = <repo>/backend   (where manage.py lives)
# REPO_ROOT = <repo>           (where src/, models/, outputs/ and .env live)
BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent

load_dotenv(REPO_ROOT / ".env")

# Make the ML package importable as `src.<module>` from anywhere in Django.
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Absolute locations for trained artifacts and precomputed outputs.
# Overridable so Docker or a server can mount them elsewhere.
MODEL_DIR = Path(os.getenv("MODEL_DIR", REPO_ROOT / "models"))
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", REPO_ROOT / "outputs"))


# --------------------------------------------------------------------------
# Helpers for reading environment variables
# --------------------------------------------------------------------------
def env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


# --------------------------------------------------------------------------
# Core security settings
# --------------------------------------------------------------------------
# No fallback on purpose: if the key is missing, Django should refuse to start.
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]

# Defaults to False so a forgotten variable never turns debug mode on.
DEBUG = env_bool("DJANGO_DEBUG", False)

# True while running `manage.py test`. The unit tests make many requests from one address,
# so the rate limit below is effectively off for them (it has its own dedicated test).
TESTING = sys.argv[1:2] == ["test"]

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")


# --------------------------------------------------------------------------
# Applications
# --------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third party
    "rest_framework",
    "corsheaders",
    # Project apps
    "customers",
    "segmentation",
    "predictions",
    "clv",
    "analytics",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    # Must sit above CommonMiddleware so CORS headers are added to responses.
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# --------------------------------------------------------------------------
# Database
# --------------------------------------------------------------------------
# Same PostgreSQL database as the analytical warehouse (raw / staging / marts).
# Django's OWN tables (auth, sessions, migrations, ...) are confined to a
# separate schema, so they can never collide with warehouse tables.
# The search_path below deliberately excludes "public" and the warehouse
# schemas: warehouse tables are always referenced explicitly, e.g. marts.pit_features.
# The schema itself is created in Phase 3, before the first `migrate`.
DB_SCHEMA = os.getenv("DJANGO_DB_SCHEMA", "django_app")
DATABASES = {
    # Django's own tables (auth, sessions, migrations) live in the django_app schema.
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["DB_NAME"],
        "USER": os.environ["DB_USER"],
        "PASSWORD": os.environ["DB_PASSWORD"],
        "HOST": os.environ["DB_HOST"],
        "PORT": os.environ["DB_PORT"],
        "OPTIONS": {"options": f"-c search_path={DB_SCHEMA}"},
    },
    # Read-only access to the analytical warehouse (staging / marts).
    # Queries use explicit schema names, e.g. marts.pit_features.
    "warehouse": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["DB_NAME"],
        "USER": os.environ["WAREHOUSE_DB_USER"],
        "PASSWORD": os.environ["WAREHOUSE_DB_PASSWORD"],
        "HOST": os.environ["DB_HOST"],
        "PORT": os.environ["DB_PORT"],
        "OPTIONS": {"options": "-c default_transaction_read_only=on"},
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# --------------------------------------------------------------------------
# Django REST Framework
# --------------------------------------------------------------------------
REST_FRAMEWORK = {
    "EXCEPTION_HANDLER": "config.api_errors.api_exception_handler",
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"]
    + (["rest_framework.renderers.BrowsableAPIRenderer"] if DEBUG else []),
    # Public, read-only API with no login: no authentication classes (session and Basic
    # authentication are not needed) and a per-IP rate limit for anonymous clients.
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "100000/min" if TESTING else os.getenv("API_THROTTLE_RATE", "120/min"),
        # Scoring typed-in or parsed rows costs CPU, so it has its own, stricter limit.
        "scoring": "100000/min" if TESTING else os.getenv("SCORING_THROTTLE_RATE", "30/min"),
        # CSV downloads read many rows, so they have a stricter limit of their own.
        "exports": "100000/min" if TESTING else os.getenv("EXPORT_THROTTLE_RATE", "10/min"),
    },
    # Number of reverse proxies in front of the app. 0 means "trust only the connecting
    # address", so a client cannot dodge the limit with a fake X-Forwarded-For header.
    # Behind a hosting proxy, set API_NUM_PROXIES (usually 1); with 0 every visitor looks
    # like the proxy and they all share one limit.
    "NUM_PROXIES": int(os.getenv("API_NUM_PROXIES", "0")),
}


# --------------------------------------------------------------------------
# CORS (browser access from the Lovable frontend)
# --------------------------------------------------------------------------
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://localhost:8080,http://localhost:3000" if DEBUG else "",
)
# Wildcard Lovable domains are convenient while developing, but in production they would let
# ANY Lovable app call this API from a browser. Outside debug mode only the exact origins in
# CORS_ALLOWED_ORIGINS are allowed (for example your published Lovable URL).
CORS_ALLOWED_ORIGIN_REGEXES = (
    [
        r"^https://[\w-]+\.lovable\.app$",
        r"^https://[\w-]+\.lovableproject\.com$",
    ]
    if DEBUG
    else []
)


# --------------------------------------------------------------------------
# Password validation
# --------------------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# --------------------------------------------------------------------------
# Internationalization
# --------------------------------------------------------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True


# --------------------------------------------------------------------------
# Static files
# --------------------------------------------------------------------------
STATIC_URL = "static/"


# --------------------------------------------------------------------------
# Email
# --------------------------------------------------------------------------
# This API sends no email (no users, no admin, no password resets), so no MAILERS
# configuration is defined. Add one only if a feature ever needs to send mail.


# --------------------------------------------------------------------------
# Production security (the defaults are safe for local development)
# --------------------------------------------------------------------------
# The API has no login and sets no cookies of its own, but these keep any cookie Django does
# set HTTPS-only once debug is off.
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

# HTTP Strict Transport Security tells browsers to use HTTPS only. Browsers remember it, so
# leave it at 0 until HTTPS works, then raise it gradually (3600, then 86400, ...).
SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", "0"))

# Set DJANGO_BEHIND_TLS_PROXY=True ONLY when a reverse proxy ends HTTPS and sets (overwrites)
# the X-Forwarded-Proto header, as most hosting platforms do. Django then knows a request was
# secure and redirects plain HTTP to HTTPS. Without such a proxy the header can be forged.
if env_bool("DJANGO_BEHIND_TLS_PROXY", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True


# --------------------------------------------------------------------------
# Logging
# --------------------------------------------------------------------------
# Everything goes to the console (stdout/stderr), which is where hosting platforms and Docker
# collect logs. Set DJANGO_LOG_LEVEL=DEBUG for more detail or WARNING for less.
LOG_LEVEL = os.getenv("DJANGO_LOG_LEVEL", "INFO").upper()

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "standard"},
        "null": {"class": "logging.NullHandler"},
    },
    # Our own loggers (customers.views, segmentation.services, ...) propagate to the root logger.
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        # Replaces Django's default handlers, which include one that emails site admins about
        # errors. This API sends no email, so everything flows to the root console handler.
        # django.request logs 4xx responses as warnings and 5xx responses as errors.
        "django": {"handlers": [], "level": LOG_LEVEL, "propagate": True},
        # Requests with an unexpected Host header (scanners and bots reach every public
        # address) are rejected with a 400. Django would log each one as an ERROR with a
        # traceback, which buries real errors. The web server's access log still shows the 400.
        "django.security.DisallowedHost": {"handlers": ["null"], "propagate": False},
        # The unit tests trigger 4xx and 5xx responses on purpose; keep their output readable.
        "django.request": {"level": "CRITICAL" if TESTING else LOG_LEVEL, "propagate": True},
    },
}


# --------------------------------------------------------------------------
# CSV exports
# --------------------------------------------------------------------------
# A download with more than this many rows is refused. The full customer list has about 95,000 rows.
# Lower it to stop bulk downloads in a public deployment.
EXPORT_MAX_ROWS = int(os.getenv("EXPORT_MAX_ROWS", "100000"))

# Lets browser code on another origin read these headers of a download.
CORS_EXPOSE_HEADERS = ["Content-Disposition", "X-Export-Row-Count"]


# --------------------------------------------------------------------------
# Scoring of new rows (POST /api/predictions/score/)
# --------------------------------------------------------------------------
# A request with more rows than this, or a body larger than this many bytes, is refused.
SCORE_MAX_ROWS = int(os.getenv("SCORE_MAX_ROWS", "2000"))
SCORE_MAX_BODY_BYTES = int(os.getenv("SCORE_MAX_BODY_BYTES", "2000000"))
