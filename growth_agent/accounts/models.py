"""Base de dados de contas (accounts.db), separada dos dados de cada utilizador."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Engine, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from growth_agent.utils.dates import utcnow

ACCOUNTS_SCHEMA_VERSION = 1


class AccountsBase(DeclarativeBase):
    pass


class UserAccount(AccountsBase):
    __tablename__ = "user_account"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str | None] = mapped_column(String(254), unique=True, nullable=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(200), nullable=True)
    linkedin_sub: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    profile_type: Mapped[str | None] = mapped_column(String(10), nullable=True)
    active_workspace: Mapped[str] = mapped_column(String(20), default="workspace", nullable=False)
    onboarding_done: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class OAuthState(AccountsBase):
    """Valor «state» de um pedido OAuth: uso único, expira em 10 minutos (proteção contra CSRF)."""

    __tablename__ = "oauth_state"

    state: Mapped[str] = mapped_column(String(80), primary_key=True)
    purpose: Mapped[str] = mapped_column(String(20), nullable=False)  # "login" ou "connect"
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


def upgrade_accounts(engine: Engine) -> int:
    with engine.begin() as conn:
        version = int(conn.exec_driver_sql("PRAGMA user_version").scalar() or 0)
        if version < 1:
            AccountsBase.metadata.create_all(conn)
            conn.exec_driver_sql(f"PRAGMA user_version = {ACCOUNTS_SCHEMA_VERSION}")
        return int(conn.exec_driver_sql("PRAGMA user_version").scalar() or 0)
