"""
Production settings — uses PostgreSQL, DEBUG=False, secure cookies.
"""
from .base import env  # noqa: F401
from .base import *  # noqa: F401, F403

DEBUG = False

# PostgreSQL for production
DATABASES = {
    "default": env.db("DATABASE_URL"),
}

# Security settings
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
X_FRAME_OPTIONS = "DENY"

# CORS — restrict to specific origins in production
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
