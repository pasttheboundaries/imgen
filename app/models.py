"""SQLAlchemy models: users (login tracking), generations, images, service settings."""

from datetime import datetime
from zoneinfo import ZoneInfo

from .extensions import db
from .config import (
    LOCAL_TIMEZONE,
    DEFAULT_DAILY_LIMIT,
    DEFAULT_MODERATION,
    DEFAULT_ALLOWED_MODELS,
)


def local_now():
    """Timezone-aware now in the user's local zone (daily-limit reset boundary)."""
    return datetime.now(ZoneInfo(LOCAL_TIMEZONE))


def local_now_naive():
    return local_now().replace(tzinfo=None)


def local_date_str():
    return local_now().strftime("%Y-%m-%d")


class User(db.Model):
    """Anyone who reached an authenticated route. Source for the admin login view."""

    __tablename__ = "users"

    email = db.Column(db.String, primary_key=True)
    role = db.Column(db.String)
    first_seen = db.Column(db.DateTime)
    last_seen = db.Column(db.DateTime)
    request_count = db.Column(db.Integer, default=0)

    @classmethod
    def touch(cls, email, role):
        if not email:
            return
        now = local_now_naive()
        user = db.session.get(cls, email)
        if user is None:
            user = cls(email=email, role=role, first_seen=now, last_seen=now, request_count=1)
            db.session.add(user)
        else:
            user.role = role
            user.last_seen = now
            user.request_count = (user.request_count or 0) + 1
        db.session.commit()

    @property
    def generation_count(self):
        return Image.query.filter_by(author_email=self.email).count()


class Generation(db.Model):
    """One generation request (may yield n image variants)."""

    __tablename__ = "generations"

    id = db.Column(db.Integer, primary_key=True)
    author_email = db.Column(db.String, index=True)
    prompt = db.Column(db.Text, nullable=False)
    model = db.Column(db.String, nullable=False)
    size = db.Column(db.String, nullable=False)
    quality = db.Column(db.String, nullable=False)
    n = db.Column(db.Integer, nullable=False, default=1)
    moderation = db.Column(db.String)
    cost_estimated = db.Column(db.Float)   # pre-generation, from the static price table
    cost_actual = db.Column(db.Float)      # from the API `usage` field when available
    local_date = db.Column(db.String, index=True)  # YYYY-MM-DD local (daily-limit bucket)
    created_at = db.Column(db.DateTime)

    images = db.relationship(
        "Image", backref="generation", cascade="all, delete-orphan", lazy="select"
    )


class Image(db.Model):
    """One stored image variant; `filename` is relative to MEDIA_ROOT."""

    __tablename__ = "images"

    id = db.Column(db.Integer, primary_key=True)
    generation_id = db.Column(db.Integer, db.ForeignKey("generations.id"))
    filename = db.Column(db.String, nullable=False)
    name = db.Column(db.String)
    note = db.Column(db.Text)
    author_email = db.Column(db.String, index=True)
    created_at = db.Column(db.DateTime)


class ServiceSettings(db.Model):
    """Singleton (id=1) holding admin-editable, service-wide controls."""

    __tablename__ = "service_settings"

    id = db.Column(db.Integer, primary_key=True)
    daily_limit = db.Column(db.Integer, default=DEFAULT_DAILY_LIMIT)
    blocked = db.Column(db.Boolean, default=False)
    allowed_models = db.Column(db.String)  # CSV whitelist
    moderation = db.Column(db.String, default=DEFAULT_MODERATION)

    @classmethod
    def get(cls):
        settings = db.session.get(cls, 1)
        if settings is None:
            settings = cls(
                id=1,
                daily_limit=DEFAULT_DAILY_LIMIT,
                blocked=False,
                allowed_models=",".join(DEFAULT_ALLOWED_MODELS),
                moderation=DEFAULT_MODERATION,
            )
            db.session.add(settings)
            db.session.commit()
        return settings

    @property
    def allowed_models_list(self):
        return [m.strip() for m in (self.allowed_models or "").split(",") if m.strip()]


def images_generated_today():
    """Sum of n across today's generations (the daily-limit unit = images)."""
    today = local_date_str()
    total = (
        db.session.query(db.func.coalesce(db.func.sum(Generation.n), 0))
        .filter(Generation.local_date == today)
        .scalar()
    )
    return int(total or 0)
