"""
Configuration, loaded from the environment (wzór: filmmed/app/config.py).

Secrets and environment-specific values come from env vars (a local `.env` is
loaded in development); nothing secret is committed. An optional external secrets
file (default ~/.imgen.env, override via IMGEN_SECRETS_FILE) is loaded LAST and
wins — keep the OPENAI_API_KEY there, chmod 660, group-writable.
"""

import os
from dotenv import load_dotenv

load_dotenv()  # local dev convenience; on the VPS env comes from the service unit

_SECRETS_FILE = os.environ.get("IMGEN_SECRETS_FILE", os.path.expanduser("~/.imgen.env"))
if os.path.exists(_SECRETS_FILE):
    load_dotenv(_SECRETS_FILE, override=True)

# ── env var names (single source of truth) ───────────────────────────────────
ENV_SECRET_KEY = "IMGEN_SECRET_KEY"
ENV_DATABASE_URL = "DATABASE_URL"
ENV_MEDIA_ROOT = "IMGEN_MEDIA_ROOT"
ENV_DEV_NO_AUTH = "DEV_NO_AUTH"
ENV_KRIGO_AUTH_VALIDATE_URL = "KRIGO_AUTH_VALIDATE_URL"
ENV_KRIGO_AUTH_SERVICE = "KRIGO_AUTH_SERVICE"
ENV_OPENAI_API_KEY = "OPENAI_API_KEY"

# ── paths ────────────────────────────────────────────────────────────────────
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_SQLITE = "sqlite:///" + os.path.join(_PROJECT_ROOT, "data", "imgen.db")
DEFAULT_MEDIA_ROOT = os.path.join(_PROJECT_ROOT, "data", "media")

# Local clock for the daily-limit reset. User is in Wrocław.
LOCAL_TIMEZONE = "Europe/Warsaw"

# Defaults for the service settings singleton (admin-editable at runtime).
DEFAULT_DAILY_LIMIT = 10
DEFAULT_MODERATION = "auto"
# Models offered to users by default; admin narrows this whitelist. Must intersect
# the pricing table (services/pricing.py) and the models the API key can access.
DEFAULT_ALLOWED_MODELS = ["gpt-image-1-mini", "gpt-image-1"]


def _as_bool(value):
    return str(value).strip().lower() in ("1", "true", "yes", "on")


class Config:
    SECRET_KEY = os.environ.get(ENV_SECRET_KEY, "dev-only-insecure-key")
    SQLALCHEMY_DATABASE_URI = os.environ.get(ENV_DATABASE_URL, _DEFAULT_SQLITE)
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    MEDIA_ROOT = os.environ.get(ENV_MEDIA_ROOT, DEFAULT_MEDIA_ROOT)

    # auth — dev fallback injects a fixed admin author until krigo_auth is wired
    DEV_NO_AUTH = _as_bool(os.environ.get(ENV_DEV_NO_AUTH, "0"))
    KRIGO_AUTH_VALIDATE_URL = os.environ.get(
        ENV_KRIGO_AUTH_VALIDATE_URL, "http://127.0.0.1:5608/auth/validate"
    )
    KRIGO_AUTH_SERVICE = os.environ.get(ENV_KRIGO_AUTH_SERVICE, "imgen")

    # OpenAI — key from env only, never in repo
    OPENAI_API_KEY = os.environ.get(ENV_OPENAI_API_KEY)
