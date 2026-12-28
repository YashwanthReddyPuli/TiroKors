"""Exercise migration of a populated legacy schema without touching public tables."""

import os
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.core.database import get_engine


def test_legacy_owner_upgrade(monkeypatch):
    url = os.getenv("TIRO_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Requires disposable PostgreSQL")
    schema = "upgrade_" + uuid4().hex
    admin = create_engine(url)
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    scoped = make_url(url).update_query_dict({"options": f"-csearch_path={schema}"})
    monkeypatch.setenv("DATABASE_URL", scoped.render_as_string(hide_password=False))
    get_settings.cache_clear()
    get_engine.cache_clear()
    try:
        cfg = Config("alembic.ini")
        command.upgrade(cfg, "0007_worker_status")
        with get_engine().begin() as conn:
            assert conn.scalar(text("SELECT current_schema()")) == schema
            conn.execute(
                text("INSERT INTO preferences(id,settings) VALUES (1, :prefs)"),
                {"prefs": '{"work_modes":["remote"]}'},
            )
            conn.execute(
                text(
                    "INSERT INTO owner_sessions(digest, expires_at) "
                    "VALUES (repeat('a',64), now() + interval '1 hour')"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO resumes(id, name, digest, content) "
                    "VALUES (gen_random_uuid(), 'Sample.pdf', repeat('b',64), 'Python')"
                )
            )
        command.upgrade(cfg, "head")
        with get_engine().begin() as conn:
            assert conn.scalar(text("SELECT settings FROM preferences")) == {
                "work_modes": ["remote"]
            }
            assert conn.scalar(text("SELECT name FROM resumes")) == "Sample.pdf"
            assert conn.scalar(text("SELECT id FROM owner_sessions")) is not None
            assert conn.scalar(text("SELECT count(*) FROM owner_auth")) == 0
            assert conn.scalar(text("SELECT count(*) FROM shortlist")) == 0
    finally:
        get_engine().dispose()
        get_engine.cache_clear()
        get_settings.cache_clear()
        with admin.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()
