"""Configuração da aplicação: valores por defeito, variáveis de ambiente, validação e ficheiros danificados."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from growth_agent.config import AppConfig, ConfigStore, load_dotenv
from growth_agent.constants import AIMode, Workspace


def test_defaults():
    cfg = AppConfig()
    assert cfg.ai_mode == AIMode.DEMO
    assert cfg.workspace is None
    assert cfg.ollama_url == "http://127.0.0.1:11434"


@pytest.mark.parametrize("url", ["http://localhost:11434", "http://127.0.0.1:11434/", "http://[::1]:11434"])
def test_local_urls_are_accepted(url):
    assert AppConfig(ollama_url=url).ollama_url == url.rstrip("/")


@pytest.mark.parametrize("url", ["http://192.168.1.10:11434", "https://api.exemplo.com", "ftp://localhost"])
def test_remote_urls_are_rejected(url):
    with pytest.raises(ValidationError):
        AppConfig(ollama_url=url)


def test_store_roundtrip(tmp_path):
    store = ConfigStore(tmp_path / "app_state.json")
    store.update(workspace=Workspace.DEMO, ai_mode=AIMode.LOCAL, ollama_model="llama3.2:3b")
    cfg = ConfigStore(tmp_path / "app_state.json").load()
    assert (cfg.workspace, cfg.ai_mode, cfg.ollama_model) == (Workspace.DEMO, AIMode.LOCAL, "llama3.2:3b")


def test_invalid_update_is_rejected_and_not_saved(tmp_path):
    store = ConfigStore(tmp_path / "app_state.json")
    with pytest.raises(ValidationError):
        store.update(ollama_timeout_s=1)
    assert store.load().ollama_timeout_s == 120


def test_corrupted_file_falls_back_to_defaults(tmp_path):
    path = tmp_path / "app_state.json"
    path.write_text("{isto não é json", encoding="utf-8")
    store = ConfigStore(path)
    assert store.load().ai_mode == AIMode.DEMO
    assert "danificado" in store.last_error


def test_invalid_stored_values_are_dropped(tmp_path):
    path = tmp_path / "app_state.json"
    path.write_text('{"ollama_model": "qwen2.5:14b", "ollama_url": "http://externo.com"}', encoding="utf-8")
    store = ConfigStore(path)
    cfg = store.load()
    assert cfg.ollama_model == "qwen2.5:14b"
    assert cfg.ollama_url == "http://127.0.0.1:11434"
    assert store.last_error


def test_environment_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "gemma3:4b")
    monkeypatch.setenv("GROWTH_AGENT_AI_MODE", "local")
    cfg = ConfigStore(tmp_path / "x.json").load()
    assert cfg.ollama_model == "gemma3:4b"
    assert cfg.ai_mode == AIMode.LOCAL


def test_dotenv_does_not_override_existing_variables(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("# comentário\nOLLAMA_MODEL=do-ficheiro\nNOVA_VARIAVEL_TESTE='valor'\n", encoding="utf-8")
    monkeypatch.setenv("OLLAMA_MODEL", "do-ambiente")
    monkeypatch.delenv("NOVA_VARIAVEL_TESTE", raising=False)
    load_dotenv(env)
    import os

    assert os.environ["OLLAMA_MODEL"] == "do-ambiente"
    assert os.environ["NOVA_VARIAVEL_TESTE"] == "valor"
    monkeypatch.delenv("NOVA_VARIAVEL_TESTE")
