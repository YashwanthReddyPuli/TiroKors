import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_credential_is_redacted():
    settings = Settings(
        database_url="postgresql+psycopg://owner:example-password-here@db:5432/tirokors",
    )
    assert "example-password-here" not in repr(settings)


def test_non_postgres_url_rejected():
    with pytest.raises(ValidationError):
        Settings(database_url="sqlite:///test.db")
