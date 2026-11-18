"""Página inicial sem sessão: criar conta, entrar e «Entrar com LinkedIn»; tratamento do regresso do LinkedIn."""

from __future__ import annotations

import html
import logging

import streamlit as st

from growth_agent.accounts.service import AccountService
from growth_agent.linkedin.flow import complete_callback
from growth_agent.linkedin.oauth import LinkedInOAuth, LinkedInSettings
from growth_agent.services.errors import DomainError
from growth_agent.ui import components as ui
from growth_agent.ui.context import get_accounts, start_session, store_linkedin_session

logger = logging.getLogger(__name__)
LOGIN_STATE_KEY = "li_login_state"


def linkedin_button(url: str, label: str) -> None:
    """Ligação na mesma janela (o LinkedIn devolve o utilizador a esta aplicação no fim da autorização)."""
    st.markdown(
        f'<a href="{html.escape(url, quote=True)}" target="_self" style="display:inline-block;padding:0.55rem '
        f'1rem;border-radius:0.6rem;background:#0A66C2;color:#fff;text-decoration:none;font-weight:600;">'
        f"{html.escape(label)}</a>",
        unsafe_allow_html=True,  # HTML gerado pela aplicação (URL e texto escapados), nunca conteúdo do utilizador
    )


def handle_oauth_callback() -> bool:
    """Processa ``?code=…&state=…`` (ou ``?error=…``) devolvido pelo LinkedIn. Devolve True se tratou um pedido."""
    params = st.query_params
    if not ({"code", "error"} & set(params.keys())) or "state" not in params:
        return False
    code, state, error = params.get("code", ""), params.get("state", ""), params.get("error", "")
    st.query_params.clear()
    settings = LinkedInSettings.from_env()
    accounts = get_accounts()
    try:
        result = complete_callback(accounts, LinkedInOAuth(settings), code=code, state=state, error=error)
    except DomainError as exc:
        ui.flash(exc.user_message, "error")
        return True
    except Exception:  # noqa: BLE001 - nunca mostrar detalhes técnicos; registar no log
        logger.exception("Falha inesperada no regresso do LinkedIn")
        ui.flash("Não foi possível concluir a ligação ao LinkedIn. Tenta novamente.", "error")
        return True
    start_session(result.user.id)
    store_linkedin_session(result.token, result.identity.sub, result.identity.name)
    if result.linked:
        ui.flash("LinkedIn associado à tua conta. Já podes publicar diretamente as publicações aprovadas.")
    elif result.created:
        ui.flash(f"Conta criada com o LinkedIn. Bem-vindo, {result.identity.name or 'utilizador'}!")
    else:
        ui.flash("Sessão iniciada com o LinkedIn.")
    return True


def _login_form(accounts: AccountService) -> None:
    with st.form("auth_login"):
        email = st.text_input("Email", autocomplete="email", max_chars=254)
        password = st.text_input("Palavra-passe", type="password", autocomplete="current-password", max_chars=128)
        if st.form_submit_button("Entrar", type="primary", width="stretch"):
            try:
                user = accounts.authenticate(email, password)
            except DomainError as exc:
                st.error(exc.user_message, icon=":material/lock:")
                return
            start_session(user.id)
            st.rerun()


def _signup_form(accounts: AccountService) -> None:
    with st.form("auth_signup"):
        name = st.text_input("Nome", max_chars=120)
        email = st.text_input("Email", autocomplete="email", max_chars=254)
        password = st.text_input("Palavra-passe", type="password", autocomplete="new-password", max_chars=128,
                                 help="Pelo menos 8 caracteres, com letras e números.")
        confirm = st.text_input("Repetir palavra-passe", type="password", autocomplete="new-password", max_chars=128)
        accepted = st.checkbox("Li o aviso de privacidade: os dados ficam guardados apenas neste computador.")
        if st.form_submit_button("Criar conta", type="primary", width="stretch"):
            if password != confirm:
                st.error("As palavras-passe não coincidem.")
                return
            if not accepted:
                st.error("Confirma que leste o aviso de privacidade.")
                return
            try:
                user = accounts.register(email, password, name)
            except DomainError as exc:
                for message in exc.messages:
                    st.error(message)
                return
            start_session(user.id)
            ui.flash("Conta criada. Escolhe agora como queres começar.")
            st.rerun()


def render() -> None:
    accounts = get_accounts()
    ui.show_flash()
    st.title("Growth Agent")
    st.markdown("Marca pessoal, marketing de conteúdos e prospeção B2B no LinkedIn, com IA local — **protótipo de "
                "produto** que funciona neste computador, sem custos.")
    left, right = st.columns([3, 2], gap="large")
    with left, st.container(border=True):
        tab_login, tab_signup = st.tabs(["Entrar", "Criar conta"])
        with tab_login:
            _login_form(accounts)
        with tab_signup:
            _signup_form(accounts)
    with right:
        with st.container(border=True):
            st.markdown("#### Entrar com LinkedIn")
            settings = LinkedInSettings.from_env()
            if settings.configured:
                if LOGIN_STATE_KEY not in st.session_state:
                    st.session_state[LOGIN_STATE_KEY] = accounts.create_oauth_state("login")
                linkedin_button(LinkedInOAuth(settings).authorization_url(st.session_state[LOGIN_STATE_KEY]),
                                "Entrar com LinkedIn")
                st.caption("Usamos o login oficial do LinkedIn (nome, email e foto) e, com a tua autorização, a "
                           "permissão para publicar no teu perfil quando o pedires.")
            else:
                st.caption("Disponível depois de configurares uma aplicação gratuita no LinkedIn Developer Portal "
                           "(ver docs/LINKEDIN_SETUP.md). Até lá, cria uma conta com email.")
        with st.expander("O que esta aplicação faz — e o que não faz", icon=":material/info:"):
            st.markdown(
                "- **Faz:** perfil pessoal ou de empresa, estratégia, publicações com IA, calendário, análise das "
                "tuas publicações e hashtags (a partir dos ficheiros que exportas do LinkedIn), rede, prospeção, "
                "mensagens com aprovação humana, CRM e dashboard.\n"
                "- **Não faz:** pesquisar ou recolher perfis de outras pessoas, enviar pedidos de ligação ou "
                "mensagens automaticamente, nem publicar sem a tua confirmação.\n"
                "- **Privacidade:** os dados ficam neste computador; cada conta tem os seus ficheiros separados."
            )
