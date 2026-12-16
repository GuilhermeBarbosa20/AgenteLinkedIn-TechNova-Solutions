"""Testes funcionais da interface com streamlit.testing (AppTest): contas, arranque e páginas (modo demo)."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")
PAGES = ["dashboard", "perfil", "agente", "estrategia", "conteudos", "calendario", "linkedin", "prospecao", "mensagens", "crm",
         "assistente", "definicoes"]


@pytest.fixture
def data_dir(tmp_path, monkeypatch):  # noqa: ANN001, ANN201
    monkeypatch.setenv("GROWTH_AGENT_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("GROWTH_AGENT_DEBUG", "1")
    monkeypatch.setenv("GROWTH_AGENT_AI_MODE", "demo")
    monkeypatch.delenv("LINKEDIN_CLIENT_ID", raising=False)
    monkeypatch.delenv("LINKEDIN_CLIENT_SECRET", raising=False)
    return tmp_path


def _user(data_dir, *, onboarded: bool = True, workspace: str = "demo") -> int:  # noqa: ANN001
    from growth_agent.accounts.service import AccountService
    from growth_agent.constants import Workspace

    accounts = AccountService(data_dir / "accounts.db")
    user = accounts.register("teste@exemplo.pt", "palavra123", "Utilizadora Teste")
    if onboarded:
        accounts.complete_onboarding(user.id, workspace=Workspace(workspace), profile_type="company")
    accounts.db.dispose()
    return user.id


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


def _page(key: str, user_id: int) -> AppTest:
    at = AppTest.from_function(_page_script, args=(key,), default_timeout=90)
    at.session_state["auth_user_id"] = user_id
    return at.run()


def _button(at: AppTest, label: str):  # noqa: ANN202
    return next(b for b in at.button if b.label == label)


def test_signup_onboarding_and_demo(data_dir):
    at = AppTest.from_file(APP, default_timeout=90).run()
    assert not at.exception
    assert at.title[0].value == "Growth Agent"
    signup = at.tabs[1]
    signup.text_input[0].input("Ana Teste")
    signup.text_input[1].input("ana@exemplo.pt")
    signup.text_input[2].input("palavra123")
    signup.text_input[3].input("palavra123")
    signup.checkbox[0].check()
    _button(at, "Criar conta").click()
    at.run()
    assert not at.exception
    assert at.title[0].value.startswith("Olá, Ana")
    _button(at, "Explorar a demonstração").click()
    at.run()
    assert not at.exception
    assert at.title[0].value == "Dashboard"
    assert any("Dados fictícios" in w.value for w in at.sidebar.warning)


def test_login_with_wrong_password_shows_generic_error(data_dir):
    _user(data_dir)
    at = AppTest.from_file(APP, default_timeout=90).run()
    login = at.tabs[0]
    login.text_input[0].input("teste@exemplo.pt")
    login.text_input[1].input("errada123")
    _button(at, "Entrar").click()
    at.run()
    assert any("Email ou palavra-passe incorretos" in e.value for e in at.error)
    login = at.tabs[0]
    login.text_input[1].input("palavra123")
    _button(at, "Entrar").click()
    at.run()
    assert not at.exception
    assert at.title[0].value == "Dashboard"


def test_pages_require_login(data_dir):
    at = AppTest.from_file(APP, default_timeout=90).run()
    assert [t.label for t in at.tabs] == ["Entrar", "Criar conta"]
    assert not any(t.value == "Dashboard" for t in at.title)


def test_real_workspace_asks_for_profile(data_dir):
    user_id = _user(data_dir, workspace="workspace")
    at = _page("conteudos", user_id)
    assert any("Configura primeiro o teu perfil" in m.value for m in at.markdown)


def test_users_do_not_see_each_others_data(data_dir):
    from growth_agent.accounts.service import AccountService
    from growth_agent.constants import Workspace

    first = _user(data_dir, workspace="workspace")
    accounts = AccountService(data_dir / "accounts.db")
    other = accounts.register("outro@exemplo.pt", "palavra123", "Outro")
    accounts.complete_onboarding(other.id, workspace=Workspace.REAL, profile_type="person")
    accounts.db.dispose()
    assert (data_dir / "users").exists() is False or not any((data_dir / "users").iterdir())
    _page("perfil", first)
    _page("perfil", other.id)
    folders = sorted(p.name for p in (data_dir / "users").iterdir())
    assert folders == sorted([str(first), str(other.id)])  # uma pasta por conta


@pytest.mark.parametrize("key", PAGES)
def test_every_page_renders_without_errors(data_dir, key):
    at = _page(key, _user(data_dir))
    assert not at.exception, at.exception
    assert not at.error, [e.value for e in at.error]
    assert at.title


def test_generate_and_save_post(data_dir):
    at = _page("conteudos", _user(data_dir))
    at.text_input(key="cc_topic").input("Automatização de relatórios de produção")
    _button(at, "Gerar publicação").click()
    at.run()
    assert not at.exception
    assert "Automatização de relatórios de produção" in at.text_area(key="cc_text").value
    assert any("modo de demonstração" in c.value for c in at.caption)
    _button(at, "Guardar como rascunho").click()
    at.run()
    assert any("guardado" in s.value for s in at.success)


def test_profile_validation_is_shown(data_dir):
    at = _page("perfil", _user(data_dir))
    at.text_input[0].input("")
    _button(at, "Guardar perfil").click()
    at.run()
    assert not at.exception
    assert any("Nome" in e.value for e in at.error)


def test_personal_profile_labels(data_dir):
    at = _page("perfil", _user(data_dir, workspace="workspace"))
    at.radio(key="prof_type").set_value("person").run()
    labels = [t.label for t in at.text_input]
    assert "Nome *" in labels and "Título profissional" in labels


def test_assistant_answers_question(data_dir):
    at = _page("assistente", _user(data_dir))
    at.chat_input[0].set_value("Que oportunidades precisam de acompanhamento?").run()
    assert not at.exception
    assert any("Seguimentos em atraso" in m.value for m in at.markdown)


def test_linkedin_plan_in_demo(data_dir):
    at = _page("linkedin", _user(data_dir))
    _button(at, "Gerar plano").click()
    at.run()
    assert not at.exception
    assert any("rascunho" in b.label for b in at.button)


def test_account_tab_without_linkedin_config(data_dir):
    at = _page("definicoes", _user(data_dir))
    assert any("não está configurada" in i.value for i in at.info)


def _posts(data_dir, user_id: int, workspace: str = "demo"):  # noqa: ANN001, ANN202
    from growth_agent.constants import Workspace
    from growth_agent.services.container import build_services
    from growth_agent.workspace import open_workspace

    db = open_workspace(data_dir / "users" / str(user_id), Workspace(workspace))
    try:
        return build_services(db).content.list()
    finally:
        db.dispose()


def test_agent_conversation_proposal_saved_with_media(data_dir):
    user_id = _user(data_dir)
    at = _page("agente", user_id)
    assert any("Modo de demonstração" in c.value for c in at.caption)
    at.chat_input[0].set_value("Quero um carrossel sobre automatizar a faturação em PME").run()
    assert not at.exception, at.exception
    assert "faturação" in at.text_area(key="agent_p1_text").value
    _button(at, "Guardar no calendário").click()
    at.run()
    assert not at.exception, at.exception
    assert any("guardada no calendário" in s.value for s in at.success)
    saved = [p for p in _posts(data_dir, user_id) if "faturação" in p.content]
    assert saved and saved[0].media_kind == "document" and saved[0].status == "in_review"


def test_content_creator_with_generated_card(data_dir):
    user_id = _user(data_dir)
    at = _page("conteudos", user_id)
    at.text_input(key="cc_topic").input("Automatização de relatórios de produção")
    _button(at, "Gerar publicação").click()
    at.run()
    at.session_state["cc_media_choice"] = "card"
    at.run()
    _button(at, "Escrever eu").click()
    at.run()
    assert not at.exception, at.exception
    assert at.text_area(key="cc_media_c_title").value  # editor do gráfico com o texto inicial
    assert any("configura primeiro a aplicação LinkedIn" in c.value for c in at.caption)
    _button(at, "Guardar como rascunho").click()
    at.run()
    assert not at.exception, at.exception
    post = next(p for p in _posts(data_dir, user_id) if "relatórios de produção" in p.title)
    assert post.media_kind == "image" and post.media_file.endswith(".png")


def test_linkedin_page_explains_own_data_in_real_workspace(data_dir):
    from growth_agent.constants import Workspace
    from growth_agent.demo.seed import DEMO_PROFILE
    from growth_agent.services.container import build_services
    from growth_agent.workspace import open_workspace

    user_id = _user(data_dir, workspace="workspace")
    db = open_workspace(data_dir / "users" / str(user_id), Workspace.REAL)
    build_services(db).profile.save(dict(DEMO_PROFILE))
    db.dispose()
    at = _page("linkedin", user_id)
    assert not at.exception, at.exception
    assert any("O teu LinkedIn" in m.value for m in at.markdown)
    assert any("r_member_social" in c.value for c in at.caption)
    assert [m.label for m in at.metric][:4] == ["Publicações", "Com estatísticas", "Ligações", "Publicadas pela app"]
