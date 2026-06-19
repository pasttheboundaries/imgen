"""
imgen — application factory.

One Flask app, two blueprints over a shared model layer:
  - gallery (shared image gallery + generation + per-image actions)
  - admin   (service controls: daily limit, block/unblock, model whitelist, login view)

Auth is delegated to krigo_auth (see app/auth.py). Image generation uses the OpenAI
Images API (see app/services/openai_images.py).
"""

import os

from flask import Flask

from .config import Config
from .extensions import db, csrf

__version__ = "0.1.0"


def create_app(config_object=Config):
    app = Flask(__name__)
    app.config.from_object(config_object)

    # ensure local data/media exists (sqlite db + image files live under data/)
    os.makedirs(app.config["MEDIA_ROOT"], exist_ok=True)

    db.init_app(app)
    csrf.init_app(app)

    from . import models  # noqa: F401  (register models before create_all)
    from .gallery import gallery_bp
    from .admin import admin_bp
    app.register_blueprint(gallery_bp)
    app.register_blueprint(admin_bp)

    with app.app_context():
        db.create_all()
        models.ServiceSettings.get()  # seed the singleton

    @app.route("/healthz")
    def healthz():
        return {"status": "ok", "version": __version__}

    @app.context_processor
    def inject_globals():
        from .auth import current_author
        return {"current_author": current_author, "app_version": __version__}

    return app
