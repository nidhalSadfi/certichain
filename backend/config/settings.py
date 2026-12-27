"""CertiChain settings. Every secret and address comes from the environment (.env at the project root)."""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
load_dotenv(PROJECT_ROOT / ".env")


def env(name, default=None):
    value = os.environ.get(name, default)
    if value is None:
        raise ImproperlyConfigured(f"{name} is not set. Run scripts/setup.ps1 or copy .env.example to .env.")
    return value


# Render tells the service its own public address.
RENDER_URL = os.environ.get("RENDER_EXTERNAL_URL", "")
RENDER_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")


def env_path(name, default):
    return Path(os.environ.get(name) or default)


SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = [host.strip() for host in env("DJANGO_ALLOWED_HOSTS", RENDER_HOST or "localhost,127.0.0.1").split(",") if host.strip()]
PUBLIC_BASE_URL = env("PUBLIC_BASE_URL", RENDER_URL or "http://localhost:8000").rstrip("/")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
    "rest_framework",
    "accounts",
    "universities",
    "students",
    "certificates",
    "blockchain",
    "verification",
    "dashboard",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "config.middleware.SecurityHeadersMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("DB_NAME"),
        "USER": env("DB_USER"),
        "PASSWORD": env("DB_PASSWORD"),
        "HOST": env("DB_HOST", "127.0.0.1"),
        "PORT": env("DB_PORT", "5432"),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,  # a serverless database drops idle connections
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Authentication ---
AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
# As strong as the PBKDF2 default, with less CPU time per sign-in. Older hashes are upgraded at the next sign-in.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.ScryptPasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24 * 3  # activation and reset links last three days

# --- Cookies and transport ---
SECURE_COOKIES = PUBLIC_BASE_URL.startswith("https://")
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = SECURE_COOKIES
SESSION_COOKIE_AGE = 60 * 60 * 8
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = SECURE_COOKIES
CSRF_TRUSTED_ORIGINS = [PUBLIC_BASE_URL]
if env("BEHIND_PROXY", "false").lower() == "true":
    # Only for a host whose proxy always sets this header itself, as Render's does.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_SSL_REDIRECT = SECURE_COOKIES
SECURE_HSTS_SECONDS = 31536000 if SECURE_COOKIES else 0
X_FRAME_OPTIONS = "DENY"

# --- REST API ---
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "config.pagination.StandardPagination",
    "EXCEPTION_HANDLER": "config.exceptions.api_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": ["config.throttling.ClientThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "login": env("THROTTLE_LOGIN", "10/min"),
        "register": env("THROTTLE_REGISTER", "20/hour"),
        "verify": env("THROTTLE_VERIFY", "60/min"),
        "rpc": env("THROTTLE_RPC", "600/min"),
    },
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}

# Header in which the host's proxy puts the visitor's address, for example CF-Connecting-IP. Used for throttling.
CLIENT_IP_HEADER = env("CLIENT_IP_HEADER", "")

# --- Frontend and files ---
FRONTEND_DIR = PROJECT_ROOT / "frontend" / "public"
STATIC_URL = "/assets/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [FRONTEND_DIR / "assets"]

# Certificates are private: they are kept in the database and only read through permission-checked views.
STORAGES = {
    "default": {"BACKEND": "certificates.storage.DatabaseStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 20
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = MAX_PDF_BYTES

# --- Blockchain ---
BLOCKCHAIN_RPC_URL = env("BLOCKCHAIN_RPC_URL", "http://127.0.0.1:8545")
BLOCKCHAIN_CHAIN_ID = int(env("BLOCKCHAIN_CHAIN_ID", "1337"))
BLOCKCHAIN_TIMEOUT = 30
CONTRACT_DEPLOYMENT_FILE = env_path("DEPLOYMENT_FILE", PROJECT_ROOT / "contracts" / "deployments" / "ganache.json")
REGISTRY_OWNER_PRIVATE_KEY = env("REGISTRY_OWNER_PRIVATE_KEY")
KEYSTORE_PASSPHRASE = env("KEYSTORE_PASSPHRASE")
MANAGED_WALLET_FUNDING_ETH = 10

# --- Email ---
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_FILE_PATH = env_path("EMAIL_FILE_PATH", PROJECT_ROOT / ".local" / "mail")
EMAIL_HOST = env("EMAIL_HOST", "localhost")
EMAIL_PORT = int(env("EMAIL_PORT", "25"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env("EMAIL_USE_TLS", "false").lower() == "true"
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "CertiChain <no-reply@certichain.test>")

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_TZ = True

TEST_RUNNER = "config.test_runner.BlockchainTestRunner"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "loggers": {"certichain": {"handlers": ["console"], "level": "INFO", "propagate": False}},
}
