"""Persistência, esquema e tratamento de bloqueios da base de dados."""

from __future__ import annotations

import pytest
from sqlalchemy.exc import OperationalError

from growth_agent.db import Database, DatabaseBusyError
from growth_agent.db.migrations import SCHEMA_VERSION, SchemaVersionError, current_version, upgrade
from growth_agent.db.models import LeadScore
from growth_agent.demo.seed import DEMO_PROFILE
from growth_agent.services.container import build_services
from tests.conftest import PROSPECT_DATA


def test_data_persists_after_restart(tmp_path):
    path = tmp_path / "persist.db"
    db = Database(path)
    services = build_services(db)
    services.profile.save(dict(DEMO_PROFILE))
    services.prospects.create(dict(PROSPECT_DATA))
    db.dispose()

    reopened = Database(path)
    services = build_services(reopened)
    assert services.profile.get().name == "TechNova Solutions"
    assert services.prospects.count() == 1
    reopened.dispose()


def test_database_is_created_when_missing(tmp_path):
    path = tmp_path / "nova" / "pasta" / "app.db"
    assert not path.exists()
    db = Database(path)
    assert path.exists()
    assert db.schema_version == SCHEMA_VERSION
    db.dispose()


def test_migrations_are_idempotent(db):
    assert upgrade(db.engine) == SCHEMA_VERSION
    assert upgrade(db.engine) == SCHEMA_VERSION


def test_newer_schema_is_rejected(db):
    with db.engine.begin() as conn:
        conn.exec_driver_sql(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
        assert current_version(conn) == SCHEMA_VERSION + 1
    with pytest.raises(SchemaVersionError):
        upgrade(db.engine)


def test_sqlite_pragmas(db):
    with db.engine.connect() as conn:
        assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
        assert conn.exec_driver_sql("PRAGMA journal_mode").scalar().lower() == "wal"


def test_foreign_key_cascade_on_delete(services, prospect, db):
    services.prospects.delete(prospect.id)
    with db.session() as s:
        assert s.query(LeadScore).count() == 0


def test_locked_database_is_reported_as_busy(db):
    with pytest.raises(DatabaseBusyError) as exc, db.session():
        raise OperationalError("UPDATE x", {}, Exception("database is locked"))
    assert "ocupada" in exc.value.user_message


def test_failed_transaction_is_rolled_back(services, profile, db):
    with pytest.raises(RuntimeError), db.session() as s:
        s.add(LeadScore(prospect_id=999, total=10, completeness=10, breakdown=[], weights={}))
        raise RuntimeError("falha a meio")
    with db.session() as s:
        assert s.query(LeadScore).count() == 0
