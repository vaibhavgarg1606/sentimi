"""The Alembic migration must create the same tables/columns as the ORM models."""

import sqlite3

from alembic import command
from alembic.config import Config

from app.models import Base


def test_alembic_upgrade_head_matches_models(tmp_path, monkeypatch):
    db_file = tmp_path / "migrated.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file}")
    # get_settings is cached; clear so the env var above is used.
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        command.upgrade(Config("alembic.ini"), "head")
    finally:
        get_settings.cache_clear()

    conn = sqlite3.connect(db_file)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"users", "sessions", "messages"} <= tables
    for table in Base.metadata.sorted_tables:
        columns = {r[1] for r in conn.execute(f"PRAGMA table_info({table.name})")}
        assert columns == {c.name for c in table.columns}, table.name
    conn.close()
