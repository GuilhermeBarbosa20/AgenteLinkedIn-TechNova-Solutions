"""Ligação à base de dados SQLite e gestão de sessões."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import URL, Engine, create_engine, event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from growth_agent.db.migrations import upgrade

logger = logging.getLogger(__name__)


class DatabaseBusyError(RuntimeError):
    """A base de dados está temporariamente bloqueada por outra operação."""

    user_message = "A base de dados está ocupada com outra operação. Aguarda uns segundos e tenta novamente."


class DatabaseError(RuntimeError):
    user_message = "Ocorreu um erro ao aceder aos dados. A operação não foi guardada."


def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:  # noqa: ANN001
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.execute("PRAGMA journal_mode = WAL")
    cursor.execute("PRAGMA busy_timeout = 5000")
    cursor.execute("PRAGMA synchronous = NORMAL")
    cursor.close()


class Database:
    """Encapsula o motor SQLAlchemy de um ficheiro SQLite (um por espaço de dados de cada utilizador).

    ``upgrade_fn`` permite reutilizar a mesma ligação para outras bases de dados (ex.: contas).
    """

    def __init__(self, path: Path, upgrade_fn: Callable[[Engine], int] = upgrade) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        url = URL.create("sqlite", database=str(path))
        self.engine: Engine = create_engine(
            url,
            connect_args={"timeout": 15, "check_same_thread": False},
        )
        event.listen(self.engine, "connect", _set_sqlite_pragmas)
        self._sessionmaker = sessionmaker(self.engine, expire_on_commit=False)
        self.schema_version = upgrade_fn(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Sessão transacional: confirma no fim ou anula tudo em caso de erro (sem gravações parciais)."""
        session = self._sessionmaker()
        try:
            yield session
            session.commit()
        except OperationalError as exc:
            session.rollback()
            if "locked" in str(exc).lower() or "busy" in str(exc).lower():
                raise DatabaseBusyError(str(exc)) from exc
            logger.exception("Erro operacional na base de dados")
            raise DatabaseError(str(exc)) from exc
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def dispose(self) -> None:
        self.engine.dispose()
