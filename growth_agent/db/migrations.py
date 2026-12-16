"""Inicialização e evolução do esquema.

Mecanismo simples e explícito: a versão do esquema fica em ``PRAGMA user_version`` e cada
migração é uma função numerada. Para alterar o esquema no futuro, acrescenta-se uma
função ``_migrate_to_N`` e incrementa-se ``SCHEMA_VERSION``. Alembic foi considerado,
mas é desproporcionado para bases de dados locais (uma por conta e por espaço).
"""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import Connection, Engine

from growth_agent.db.models import Base

SCHEMA_VERSION = 3


class SchemaVersionError(RuntimeError):
    pass


def _migrate_to_1(conn: Connection) -> None:
    Base.metadata.create_all(conn)


def _columns(conn: Connection, table: str) -> set[str]:
    return {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")}


def _migrate_to_2(conn: Connection) -> None:
    """Perfil pessoal/empresa e dados importados do LinkedIn (ligações e publicações)."""
    existing = _columns(conn, "company_profile")
    additions = {
        "profile_type": "VARCHAR(10) NOT NULL DEFAULT 'company'",
        "headline": "VARCHAR(220) NOT NULL DEFAULT ''",
        "skills": "JSON NOT NULL DEFAULT '[]'",
    }
    for column, definition in additions.items():
        if column not in existing:
            conn.exec_driver_sql(f"ALTER TABLE company_profile ADD COLUMN {column} {definition}")
    Base.metadata.create_all(conn)  # cria apenas as tabelas novas (network_contact, linkedin_post)


def _migrate_to_3(conn: Connection) -> None:
    """Média nas publicações: imagem, documento (PDF), vídeo ou sondagem."""
    existing = _columns(conn, "content_post")
    additions = {
        "media_kind": "VARCHAR(20) NOT NULL DEFAULT 'none'",
        "media_file": "VARCHAR(200) NOT NULL DEFAULT ''",
        "media_meta": "JSON NOT NULL DEFAULT '{}'",
    }
    for column, definition in additions.items():
        if column not in existing:
            conn.exec_driver_sql(f"ALTER TABLE content_post ADD COLUMN {column} {definition}")


MIGRATIONS: dict[int, Callable[[Connection], None]] = {
    1: _migrate_to_1,
    2: _migrate_to_2,
    3: _migrate_to_3,
}


def current_version(conn: Connection) -> int:
    return int(conn.exec_driver_sql("PRAGMA user_version").scalar() or 0)


def upgrade(engine: Engine) -> int:
    """Aplica as migrações em falta e devolve a versão final do esquema."""
    with engine.begin() as conn:
        version = current_version(conn)
        if version > SCHEMA_VERSION:
            raise SchemaVersionError(
                "Esta base de dados foi criada por uma versão mais recente da aplicação."
            )
        for target in range(version + 1, SCHEMA_VERSION + 1):
            MIGRATIONS[target](conn)
            conn.exec_driver_sql(f"PRAGMA user_version = {int(target)}")
        return current_version(conn)


def recreate(engine: Engine) -> None:
    """Apaga e recria todas as tabelas (usado ao repor a demonstração)."""
    with engine.begin() as conn:
        Base.metadata.drop_all(conn)
        conn.exec_driver_sql("PRAGMA user_version = 0")
    upgrade(engine)
