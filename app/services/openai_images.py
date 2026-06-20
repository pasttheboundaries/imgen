"""
OpenAI Images API client wrapper.

generate_images() calls /v1/images/generations, decodes the returned base64 PNGs and
writes them under MEDIA_ROOT, returning the saved filenames plus raw usage. gpt-image
models always return b64_json (no url response_format).

Phase 2 will add edit_image() -> /v1/images/edits (image + mask + prompt) for inpainting.
"""

import os
import base64
import uuid

from flask import current_app
from openai import OpenAI, OpenAIError


class GenerationError(Exception):
    """User-facing generation failure (config, API error, or content rejection)."""


def _client():
    key = current_app.config.get("OPENAI_API_KEY")
    if not key:
        raise GenerationError("Brak OPENAI_API_KEY w konfiguracji serwera.")
    return OpenAI(api_key=key)


def _friendly(exc):
    msg = getattr(exc, "message", None) or str(exc)
    return f"Błąd OpenAI: {msg}"


def generate_images(prompt, model, size, quality, n, moderation, user):
    """Generate n images and persist them. Returns {filenames, usage}.

    Raises GenerationError on misconfiguration, API error or content rejection;
    the caller must NOT record anything (no limit consumed) on raise.
    """
    client = _client()

    kwargs = dict(
        model=model,
        prompt=prompt,
        n=int(n),
        size=size,
        quality=quality,
        user=user,
    )
    if moderation:
        # `moderation` (gpt-image only) is not a named param in openai==1.51.0;
        # send it through extra_body so it reaches the request JSON unmodified.
        kwargs["extra_body"] = {"moderation": moderation}

    try:
        resp = client.images.generate(**kwargs)
    except OpenAIError as exc:
        raise GenerationError(_friendly(exc))

    media_root = current_app.config["MEDIA_ROOT"]
    os.makedirs(media_root, exist_ok=True)

    filenames = []
    for item in resp.data:
        b64 = getattr(item, "b64_json", None)
        if not b64:
            continue
        fname = f"{uuid.uuid4().hex}.png"
        with open(os.path.join(media_root, fname), "wb") as fh:
            fh.write(base64.b64decode(b64))
        filenames.append(fname)

    if not filenames:
        raise GenerationError("OpenAI nie zwróciło żadnego obrazu.")

    return {"filenames": filenames, "usage": getattr(resp, "usage", None)}
