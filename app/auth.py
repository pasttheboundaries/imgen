"""
Authentication — single swappable interface over krigo_auth (wzór: filmmed/app/auth.py).

The app talks to auth through three names: `current_author()`, `@require_author`,
`@require_admin`. The krigo_auth wiring lives behind them.

Contract (krigo_auth README + app/api.py):
  - krigo_auth sets an HttpOnly cookie `krigo_jwt`; we never see JWT_SECRET.
  - We validate per request with GET {VALIDATE_URL}?service={SERVICE}, forwarding the
    cookie. 200 -> ok (+ {sub, role}); 401 -> not logged in; 403 -> not a member.

Identity (sub=email, role) IS exposed by validate; we use it for the shared gallery's
author attribution, the per-user login/usage view in the admin panel, and the OpenAI
`user` parameter. Every authenticated request upserts a User row (login tracking).

Dev fallback: DEV_NO_AUTH=1 injects a fixed admin author so the app runs locally
before krigo_auth is reachable.
"""

from functools import wraps

import requests
from flask import current_app, request, redirect, g

KRIGO_JWT_COOKIE = "krigo_jwt"
KRIGO_AUTH_LOGIN_URL = "/auth/login"
KRIGO_AUTH_TIMEOUT_SEC = 3
DEV_AUTHOR_EMAIL = "dev@imgen.local"


class Author:
    """Minimal identity the app needs. Extend when krigo_auth exposes more."""

    def __init__(self, email, role=None):
        self.email = email
        self.role = role

    @property
    def is_admin(self):
        return self.role == "admin"

    def __repr__(self):
        return f"<Author {self.email} role={self.role}>"


def _validate_with_krigo_auth():
    """Return an Author on success, or an int HTTP status (401/403) on failure."""
    token = request.cookies.get(KRIGO_JWT_COOKIE)
    if not token:
        return 401

    service = current_app.config["KRIGO_AUTH_SERVICE"]
    url = f"{current_app.config['KRIGO_AUTH_VALIDATE_URL']}?service={service}"
    try:
        resp = requests.get(
            url,
            cookies={KRIGO_JWT_COOKIE: token},
            timeout=KRIGO_AUTH_TIMEOUT_SEC,
        )
    except requests.exceptions.RequestException:
        return 401

    if resp.status_code == 200:
        data = resp.json()
        return Author(email=data.get("sub"), role=data.get("role"))
    if resp.status_code == 403:
        return 403
    return 401


def _record_request(author):
    """Upsert the User row once per request (login tracking for the admin panel)."""
    if g.get("_user_recorded"):
        return
    g._user_recorded = True
    from .models import User  # lazy to avoid circular import
    User.touch(author.email, author.role)


def current_author():
    """The authenticated author for this request, or None. Cached on `g`.

    Views are normally reached through @require_author, which sets g.author; this
    lazily resolves for any other caller (e.g. templates)."""
    if "author" in g:
        return g.author

    if current_app.config["DEV_NO_AUTH"]:
        g.author = Author(email=DEV_AUTHOR_EMAIL, role="admin")
    else:
        result = _validate_with_krigo_auth()
        g.author = result if isinstance(result, Author) else None

    if g.author is not None:
        _record_request(g.author)
    return g.author


def require_author(view):
    """Gate a view behind krigo_auth. 401 -> redirect to login; 403 -> forbidden."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_app.config["DEV_NO_AUTH"]:
            g.author = Author(email=DEV_AUTHOR_EMAIL, role="admin")
            _record_request(g.author)
            return view(*args, **kwargs)

        result = _validate_with_krigo_auth()
        if isinstance(result, Author):
            g.author = result
            _record_request(g.author)
            return view(*args, **kwargs)
        if result == 403:
            return ("forbidden", 403)
        return redirect(f"{KRIGO_AUTH_LOGIN_URL}?next={request.path}")

    return wrapped


def require_admin(view):
    """Gate a view behind krigo_auth AND the admin role for this service."""

    @wraps(view)
    @require_author
    def wrapped(*args, **kwargs):
        author = current_author()
        if author is None or not author.is_admin:
            return ("forbidden", 403)
        return view(*args, **kwargs)

    return wrapped
