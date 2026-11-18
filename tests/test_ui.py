"""Testes funcionais da interface com streamlit.testing (AppTest), no modo de demonstração."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")
PAGES = ["dashboard", "perfil", "estrategia", "conteudos", "calendario", "prospecao", "mensagens", "crm",
         "assistente", "definicoes"]


@pytest.fixture
def data_dir(tmp_path, monkeypatch):  # noqa: ANN001, ANN201
    monkeypatch.setenv("GROWTH_AGENT_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("GROWTH_AGENT_DEBUG", "1")
    monkeypatch.setenv("GROWTH_AGENT_AI_MODE", "demo")
    return tmp_path


def _page_script(page_key: str) -> None:
    import streamlit as st

    from growth_agent.ui import components as ui
    from growth_agent.ui import navigation
    from growth_agent.ui.context import get_context

    pages = navigation.build_pages()
    st.navigation(pages, position="hidden")
    ctx = get_context()
    ui.sidebar(ctx)
    navigation._renderers()[page_key]()


def _open_demo(data_dir) -> None:  # noqa: ANN001
    from growth_agent.config import ConfigStore
    from growth_agent.constants import Workspace

    ConfigStore(data_dir / "app_state.json").update(workspace=Workspace.DEMO)


def _page(key: str) -> AppTest:
    at = AppTest.from_function(_page_script, args=(key,), default_timeout=90)
    return at.run()


def test_onboarding_and_demo_start(data_dir):
    at = AppTest.from_file(APP, default_timeout=90).run()
    assert not at.exception
    assert at.title[0].value == "LinkedIn AI Growth Agent"
    assert [b.label for b in at.button][:2] == ["Explorar a demonstração", "Configurar a minha empresa"]
    at.button[0].click().run()
    assert not at.exception
    assert at.title[0].value == "Dashboard"
    assert any("Dados fictícios" in w.value for w in at.sidebar.warning)


def test_real_workspace_asks_for_profile(data_dir):
    at = AppTest.from_file(APP, default_timeout=90).run()
    at.button[1].click().run()
    assert not at.exception
    at = _page("conteudos")
    assert any("Configura primeiro o perfil" in m.value for m in at.markdown)


@pytest.mark.parametrize("key", PAGES)
def test_every_page_renders_without_errors(data_dir, key):
    _open_demo(data_dir)
    at = _page(key)
    assert not at.exception, at.exception
    assert not at.error, [e.value for e in at.error]
    assert at.title


def test_generate_and_save_post(data_dir):
    _open_demo(data_dir)
    at = _page("conteudos")
    at.text_input(key="cc_topic").input("Automatização de relatórios de produção")
    next(b for b in at.button if b.label == "Gerar publicação").click()
    at.run()
    assert not at.exception
    text = at.text_area(key="cc_text").value
    assert "Automatização de relatórios de produção" in text
    assert any("modo de demonstração" in c.value for c in at.caption)
    next(b for b in at.button if b.label == "Guardar como rascunho").click()
    at.run()
    assert any("guardado" in s.value for s in at.success)


def test_profile_validation_is_shown(data_dir):
    _open_demo(data_dir)
    at = _page("perfil")
    at.text_input[0].input("")
    next(b for b in at.button if b.label == "Guardar perfil").click()
    at.run()
    assert not at.exception
    assert any("Nome da empresa" in e.value for e in at.error)


def test_assistant_answers_suggested_question(data_dir):
    _open_demo(data_dir)
    at = _page("assistente")
    at.chat_input[0].set_value("Que oportunidades precisam de acompanhamento?").run()
    assert not at.exception
    assert any("Seguimentos em atraso" in m.value for m in at.markdown)
