"""Inicialização e evolução do esquema.

Mecanismo simples e explícito: a versão do esquema fica em ``PRAGMA user_version`` e cada
migração é uma função numerada. Para alterar o esquema no futuro, acrescenta-se uma
função ``_migrate_to_N`` e incrementa-se ``SCHEMA_VERSION``. Alembic foi considerado,
mas é desproporcionado para uma base de dados local de utilizador único.
"""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import Connection, Engine

from growth_agent.db.models import Base

SCHEMA_VERSION = 1


class SchemaVersionError(RuntimeError):
    pass


def _migrate_to_1(conn: Connection) -> None:
    Base.metadata.create_all(conn)


MIGRATIONS: dict[int, Callable[[Connection], None]] = {
    1: _migrate_to_1,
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
