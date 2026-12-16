"""Contexto partilhado pelas páginas: utilizador autenticado, base de dados do espaço ativo, serviços e IA.

Cada conta tem a sua pasta de dados (``<dados>/users/<id>/``) com dois ficheiros SQLite: a demonstração
(``demo.db``) e os dados reais (``workspace.db``). A separação é física: um utilizador nunca abre a base de
dados de outro. A sessão vive na memória do Streamlit (recarregar a página obriga a entrar de novo).
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from logging.handlers import RotatingFileHandler
from pathlib import Path

import streamlit as st

from growth_agent.accounts.models import UserAccount
from growth_agent.accounts.service import AccountService
from growth_agent.ai.base import ProviderStatus
from growth_agent.ai.claude_provider import api_key_configured
from growth_agent.ai.engine import AIEngine
from growth_agent.ai.factory import build_provider
from growth_agent.config import AppConfig, ConfigStore, data_dir, default_store
from growth_agent.constants import AIMode, Workspace
from growth_agent.db import Database
from growth_agent.linkedin.oauth import LinkedInSettings, LinkedInToken
from growth_agent.services.container import Services, build_engine, build_services
from growth_agent.services.errors import NotFound
from growth_agent.workspace import open_workspace

SESSION_USER = "auth_user_id"
SESSION_LINKEDIN = "linkedin_session"

_DATABASES: dict[str, Database] = {}
_DB_LOCK = threading.Lock()


@dataclass
class AppContext:
    config: AppConfig
    store: ConfigStore
    accounts: AccountService
    user: UserAccount
    workspace: Workspace
    db: Database
    services: Services
    engine: AIEngine
    linkedin: LinkedInSettings

    @property
    def is_demo_workspace(self) -> bool:
        return self.workspace == Workspace.DEMO

    @property
    def linkedin_token(self) -> LinkedInToken | None:
        return linkedin_session_token()

    @property
    def linkedin_sub(self) -> str | None:
        data = st.session_state.get(SESSION_LINKEDIN) or {}
        return data.get("sub")


@st.cache_resource(show_spinner=False)
def _configure_logging(directory: str) -> None:
    path = Path(directory)
    path.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(path / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger("growth_agent")
    root.setLevel(logging.INFO)
    root.addHandler(handler)


@st.cache_resource(show_spinner=False)
def _accounts(path: str) -> AccountService:
    return AccountService(Path(path))


def get_store() -> ConfigStore:
    return default_store()


def users_dir() -> Path:
    return data_dir() / "users"


def get_accounts() -> AccountService:
    directory = data_dir()
    _configure_logging(str(directory))
    return _accounts(str(directory / "accounts.db"))


def user_database(user_id: int, workspace: Workspace) -> Database:
    folder = users_dir() / str(user_id)
    key = str(folder / f"{workspace.value}.db")
    with _DB_LOCK:
        db = _DATABASES.get(key)
        if db is None:
            db = open_workspace(folder, workspace)
            _DATABASES[key] = db
        return db


def close_user_databases(user_id: int) -> None:
    """Fecha as ligações às bases de dados de um utilizador (necessário antes de apagar os ficheiros)."""
    prefix = str(users_dir() / str(user_id))
    with _DB_LOCK:
        for key in [k for k in _DATABASES if k.startswith(prefix)]:
            _DATABASES.pop(key).dispose()


# --- Sessão -------------------------------------------------------------------------------------------

def current_user_id() -> int | None:
    value = st.session_state.get(SESSION_USER)
    return int(value) if value is not None else None


def start_session(user_id: int) -> None:
    st.session_state[SESSION_USER] = user_id


def end_session() -> None:
    for key in list(st.session_state):
        del st.session_state[key]


def current_user() -> UserAccount | None:
    user_id = current_user_id()
    if user_id is None:
        return None
    try:
        return get_accounts().get(user_id)
    except NotFound:
        end_session()
        return None


def store_linkedin_session(token: LinkedInToken, sub: str, name: str) -> None:
    """O token do LinkedIn fica só na memória da sessão (não é gravado em disco)."""
    st.session_state[SESSION_LINKEDIN] = {"token": token, "sub": sub, "name": name}


def linkedin_session_token() -> LinkedInToken | None:
    data = st.session_state.get(SESSION_LINKEDIN) or {}
    token = data.get("token")
    if token is None or token.expired:
        return None
    return token


def clear_linkedin_session() -> None:
    st.session_state.pop(SESSION_LINKEDIN, None)


# --- Contexto -----------------------------------------------------------------------------------------

def get_context() -> AppContext | None:
    """Contexto do utilizador autenticado e com o arranque concluído, ou None."""
    user = current_user()
    if user is None or not user.onboarding_done:
        return None
    store = get_store()
    config = store.load()
    workspace = Workspace(user.active_workspace) if user.active_workspace in {"demo", "workspace"} else Workspace.REAL
    db = user_database(user.id, workspace)
    services = build_services(db, config)
    return AppContext(config, store, get_accounts(), user, workspace, db, services, build_engine(config, services),
                      LinkedInSettings.from_env())


def require_context() -> AppContext:
    ctx = get_context()
    if ctx is None:
        st.info("Inicia sessão e conclui o arranque na página inicial.")
        st.stop()
    return ctx


@st.cache_data(ttl=20, show_spinner=False)
def _provider_status(mode: str, url: str, model: str) -> ProviderStatus:
    config = AppConfig(ai_mode=mode, ollama_url=url, ollama_model=model)
    return build_provider(config).status()


@st.cache_data(ttl=300, show_spinner=False)
def _claude_status(model: str, key_present: bool) -> ProviderStatus:  # noqa: ARG001 — a chave entra só na chave da cache
    return build_provider(AppConfig(ai_mode=AIMode.CLAUDE, claude_model=model)).status()


def provider_status(config: AppConfig) -> ProviderStatus:
    if config.ai_mode == AIMode.CLAUDE:
        return _claude_status(config.claude_model, api_key_configured())
    return _provider_status(config.ai_mode.value, config.ollama_url, config.ollama_model)


def clear_provider_status() -> None:
    _provider_status.clear()
    _claude_status.clear()
