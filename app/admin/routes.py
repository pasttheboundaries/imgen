"""Admin panel (krigo_auth role 'admin' for this service)."""

from flask import render_template, request, redirect, url_for, flash, abort

from . import admin_bp
from ..auth import require_admin
from ..extensions import db
from ..models import User, Image, ServiceSettings, images_generated_today
from ..services.pricing import PRICING
from ..gallery.routes import _delete_image


@admin_bp.route("/")
@require_admin
def dashboard():
    settings = ServiceSettings.get()
    users = User.query.order_by(User.last_seen.desc()).all()
    return render_template(
        "admin/dashboard.html",
        settings=settings,
        users=users,
        used_today=images_generated_today(),
        known_models=sorted(PRICING.keys()),
    )


@admin_bp.route("/limit", methods=["POST"])
@require_admin
def set_limit():
    settings = ServiceSettings.get()
    try:
        settings.daily_limit = max(0, int(request.form.get("daily_limit", settings.daily_limit)))
        db.session.commit()
        flash(f"Dzienny limit ustawiony na {settings.daily_limit}.", "success")
    except (TypeError, ValueError):
        flash("Nieprawidłowa wartość limitu.", "error")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/block", methods=["POST"])
@require_admin
def block():
    settings = ServiceSettings.get()
    settings.blocked = True
    db.session.commit()
    flash("Serwis zablokowany — generacja wyłączona.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/unblock", methods=["POST"])
@require_admin
def unblock():
    settings = ServiceSettings.get()
    settings.blocked = False
    db.session.commit()
    flash("Serwis odblokowany.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/models", methods=["POST"])
@require_admin
def set_models():
    settings = ServiceSettings.get()
    # checkboxes named "models"; keep only those that have a pricing entry
    selected = [m for m in request.form.getlist("models") if m in PRICING]
    if not selected:
        flash("Wybierz co najmniej jeden model (z dostępną ceną).", "error")
        return redirect(url_for("admin.dashboard"))
    settings.allowed_models = ",".join(selected)
    db.session.commit()
    flash(f"Whitelist modeli: {settings.allowed_models}.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/images/<int:image_id>/delete", methods=["POST"])
@require_admin
def delete_image(image_id):
    image = db.session.get(Image, image_id) or abort(404)
    _delete_image(image)
    db.session.commit()
    flash("Usunięto obraz.", "success")
    return redirect(url_for("gallery.index"))
