from app.extensions import db
from app.models import ServiceSettings, Generation, local_date_str, local_now_naive
from app.services.limits import check_can_generate


def test_blocked_service(app):
    with app.app_context():
        s = ServiceSettings.get()
        s.blocked = True
        db.session.commit()
        assert "zablokowany" in check_can_generate("gpt-image-1", 1)


def test_model_not_whitelisted(app):
    with app.app_context():
        s = ServiceSettings.get()
        s.blocked = False
        s.allowed_models = "gpt-image-1-mini"
        db.session.commit()
        assert "nie jest dozwolony" in check_can_generate("gpt-image-1", 1)


def test_daily_limit_counts_sum_of_n(app):
    with app.app_context():
        s = ServiceSettings.get()
        s.blocked = False
        s.daily_limit = 5
        s.allowed_models = "gpt-image-1"
        db.session.commit()

        db.session.add(Generation(
            author_email="a@b", prompt="x", model="gpt-image-1",
            size="1024x1024", quality="low", n=4,
            local_date=local_date_str(), created_at=local_now_naive(),
        ))
        db.session.commit()

        assert check_can_generate("gpt-image-1", 1) is None   # 4 + 1 == 5 OK
        assert check_can_generate("gpt-image-1", 2) is not None  # 4 + 2 > 5 blocked
