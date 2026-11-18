"""Contexto partilhado pelas páginas: configuração, base de dados do espaço ativo, serviços e motor de IA."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from logging.handlers import RotatingFileHandler
from pathlib import Path

import streamlit as st

from growth_agent.ai.base import ProviderStatus
from growth_agent.ai.engine import AIEngine
from growth_agent.ai.factory import build_provider
from growth_agent.config import AppConfig, ConfigStore, data_dir, default_store
from growth_agent.constants import Workspace
from growth_agent.db import Database
from growth_agent.services.container import Services, build_engine, build_services
from growth_agent.workspace import open_workspace


@dataclass
class AppContext:
    config: AppConfig
    store: ConfigStore
    workspace: Workspace
    db: Database
    services: Services
    engine: AIEngine

    @property
    def is_demo_workspace(self) -> bool:
        return self.workspace == Workspace.DEMO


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
def _database(directory: str, workspace: str) -> Database:
    return open_workspace(Path(directory), Workspace(workspace))


def get_store() -> ConfigStore:
    return default_store()


def get_context() -> AppContext | None:
    """Devolve o contexto do espaço ativo, ou None se o utilizador ainda não escolheu como começar."""
    directory = str(data_dir())
    _configure_logging(directory)
    store = get_store()
    config = store.load()
    if config.workspace is None:
        return None
    db = _database(directory, config.workspace.value)
    services = build_services(db, config)
    return AppContext(config, store, config.workspace, db, services, build_engine(config, services))


def require_context() -> AppContext:
    ctx = get_context()
    if ctx is None:
        st.info("Escolhe primeiro como queres começar na página inicial.")
        st.stop()
    return ctx


@st.cache_data(ttl=20, show_spinner=False)
def _provider_status(mode: str, url: str, model: str) -> ProviderStatus:
    config = AppConfig(ai_mode=mode, ollama_url=url, ollama_model=model)
    return build_provider(config).status()


def provider_status(config: AppConfig) -> ProviderStatus:
    return _provider_status(config.ai_mode.value, config.ollama_url, config.ollama_model)


def clear_provider_status() -> None:
    _provider_status.clear()
