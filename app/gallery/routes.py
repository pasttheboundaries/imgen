"""User-facing routes: shared gallery + generation + per-image actions."""

import os

from flask import (
    render_template, request, redirect, url_for, flash, jsonify,
    send_from_directory, current_app, abort,
)

from . import gallery_bp
from ..auth import require_author, current_author
from ..extensions import db
from ..models import (
    Generation, Image, ServiceSettings, images_generated_today,
    local_now_naive, local_date_str,
)
from ..services.pricing import SIZES, QUALITIES, estimate_cost, actual_cost, pricing_json
from ..services.limits import check_can_generate
from ..services.openai_images import generate_images, GenerationError

MAX_N = 10


@gallery_bp.route("/")
@require_author
def index():
    images = Image.query.order_by(Image.id.desc()).all()
    return render_template("gallery/index.html", images=images, author=current_author())


@gallery_bp.route("/generate", methods=["GET"])
@require_author
def generate_form():
    settings = ServiceSettings.get()
    return render_template(
        "gallery/generate.html",
        models=settings.allowed_models_list,
        sizes=SIZES,
        qualities=QUALITIES,
        max_n=MAX_N,
        used_today=images_generated_today(),
        daily_limit=settings.daily_limit,
        blocked=settings.blocked,
        pricing=pricing_json(),
    )


@gallery_bp.route("/generate", methods=["POST"])
@require_author
def generate():
    author = current_author()
    settings = ServiceSettings.get()

    prompt = (request.form.get("prompt") or "").strip()
    model = request.form.get("model") or ""
    size = request.form.get("size") or ""
    quality = request.form.get("quality") or ""
    try:
        n = int(request.form.get("n", 1))
    except (TypeError, ValueError):
        n = 1
    n = max(1, min(n, MAX_N))

    if not prompt:
        flash("Podaj prompt.", "error")
        return redirect(url_for("gallery.generate_form"))
    if size not in SIZES or quality not in QUALITIES:
        flash("Nieprawidłowy rozmiar lub jakość.", "error")
        return redirect(url_for("gallery.generate_form"))

    err = check_can_generate(model, n)
    if err:
        flash(err, "error")
        return redirect(url_for("gallery.generate_form"))

    estimated = estimate_cost(model, size, quality, n)

    try:
        result = generate_images(
            prompt=prompt, model=model, size=size, quality=quality,
            n=n, moderation=settings.moderation, user=author.email,
        )
    except GenerationError as exc:
        # rejected/failed: nothing saved, no limit consumed
        flash(str(exc), "error")
        return redirect(url_for("gallery.generate_form"))

    filenames = result["filenames"]
    gen = Generation(
        author_email=author.email, prompt=prompt, model=model, size=size,
        quality=quality, n=n, moderation=settings.moderation,
        cost_estimated=estimated,
        cost_actual=actual_cost(model, size, quality, len(filenames)),
        local_date=local_date_str(), created_at=local_now_naive(),
    )
    db.session.add(gen)
    db.session.flush()
    for fname in filenames:
        db.session.add(Image(
            generation_id=gen.id, filename=fname,
            author_email=author.email, created_at=local_now_naive(),
        ))
    db.session.commit()

    flash(f"Wygenerowano {len(filenames)} obraz(y/ów).", "success")
    return redirect(url_for("gallery.index"))


@gallery_bp.route("/api/estimate")
@require_author
def api_estimate():
    model = request.args.get("model", "")
    size = request.args.get("size", "")
    quality = request.args.get("quality", "")
    try:
        n = int(request.args.get("n", 1))
    except (TypeError, ValueError):
        n = 1
    cost = estimate_cost(model, size, quality, max(1, min(n, MAX_N)))
    return jsonify({"cost": cost})


@gallery_bp.route("/media/<int:image_id>")
@require_author
def media(image_id):
    image = db.session.get(Image, image_id) or abort(404)
    return send_from_directory(current_app.config["MEDIA_ROOT"], image.filename)


@gallery_bp.route("/images/<int:image_id>/download")
@require_author
def download(image_id):
    image = db.session.get(Image, image_id) or abort(404)
    download_name = (image.name or image.filename)
    if not download_name.lower().endswith(".png"):
        download_name += ".png"
    return send_from_directory(
        current_app.config["MEDIA_ROOT"], image.filename,
        as_attachment=True, download_name=download_name,
    )


@gallery_bp.route("/images/<int:image_id>/rename", methods=["POST"])
@require_author
def rename(image_id):
    image = db.session.get(Image, image_id) or abort(404)
    image.name = (request.form.get("name") or "").strip() or None
    db.session.commit()
    flash("Zaktualizowano nazwę.", "success")
    return redirect(url_for("gallery.index"))


@gallery_bp.route("/images/<int:image_id>/note", methods=["POST"])
@require_author
def note(image_id):
    image = db.session.get(Image, image_id) or abort(404)
    image.note = (request.form.get("note") or "").strip() or None
    db.session.commit()
    flash("Zaktualizowano notatkę.", "success")
    return redirect(url_for("gallery.index"))


@gallery_bp.route("/images/<int:image_id>/delete", methods=["POST"])
@require_author
def delete(image_id):
    image = db.session.get(Image, image_id) or abort(404)
    _delete_image(image)
    db.session.commit()
    flash("Usunięto obraz.", "success")
    return redirect(url_for("gallery.index"))


def _delete_image(image):
    """Remove the file from disk then the DB row (avoid orphaned files)."""
    path = os.path.join(current_app.config["MEDIA_ROOT"], image.filename)
    try:
        os.remove(path)
    except OSError:
        pass
    db.session.delete(image)
