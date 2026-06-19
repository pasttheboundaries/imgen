import pytest

from app import create_app


@pytest.fixture
def app(tmp_path):
    class TestConfig:
        TESTING = True
        SECRET_KEY = "test"
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'test.db'}"
        SQLALCHEMY_TRACK_MODIFICATIONS = False
        MEDIA_ROOT = str(tmp_path / "media")
        DEV_NO_AUTH = True
        KRIGO_AUTH_VALIDATE_URL = "http://127.0.0.1:5608/auth/validate"
        KRIGO_AUTH_SERVICE = "imgen"
        OPENAI_API_KEY = "test-key"
        WTF_CSRF_ENABLED = False

    return create_app(TestConfig)


@pytest.fixture
def client(app):
    return app.test_client()
