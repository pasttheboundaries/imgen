import os

from flask import current_app

import app.auth as authmod
import app.gallery.routes as gallery_routes
from app.auth import Author
from app.models import Image


def test_admin_panel_open_to_admin_in_dev(client):
    # DEV_NO_AUTH injects a fixed admin author
    assert client.get("/admin/").status_code == 200


def test_admin_panel_forbidden_for_non_admin(client, monkeypatch):
    monkeypatch.setattr(authmod, "current_author", lambda: Author("u@x", "user"))
    resp = client.get("/admin/")
    assert resp.status_code == 403


def test_generate_flow_saves_image(client, monkeypatch):
    def fake_generate(**kwargs):
        media = current_app.config["MEDIA_ROOT"]
        os.makedirs(media, exist_ok=True)
        fname = "fake.png"
        with open(os.path.join(media, fname), "wb") as fh:
            fh.write(b"\x89PNG")
        return {"filenames": [fname], "usage": None}

    monkeypatch.setattr(gallery_routes, "generate_images", fake_generate)

    resp = client.post(
        "/generate",
        data={"prompt": "kot", "model": "gpt-image-1", "size": "1024x1024",
              "quality": "low", "n": "1"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    with client.application.app_context():
        assert Image.query.count() == 1
