"""WSGI entrypoint for gunicorn / mod_wsgi.

On the VPS, env/secrets live OUTSIDE the repo. Load them here BEFORE importing the
app, because app.config reads env vars at import time. Absent in local dev (no-op).
"""

import os
from dotenv import load_dotenv

VPS_SECRETS_FILE = "/etc/krigo/imgen/secrets.env"
if os.path.exists(VPS_SECRETS_FILE):
    load_dotenv(VPS_SECRETS_FILE)

from app import create_app

application = create_app()  # mod_wsgi expects `application`
app = application           # gunicorn convenience

if __name__ == "__main__":
    application.run(host="127.0.0.1", port=5614, debug=True)
