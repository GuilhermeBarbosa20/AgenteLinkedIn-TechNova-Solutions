"""Ponto de entrada da aplicação Streamlit.

Executar com:  streamlit run app.py

Fluxo: regresso do LinkedIn (se existir) → sessão (entrar/criar conta) → arranque da primeira vez →
aplicação com navegação lateral.
"""

from __future__ import annotations

import logging
import os

import streamlit as st

st.set_page_config(
    page_title="Growth Agent",
    page_icon=":material/trending_up:",
    layout="wide",
    initial_sidebar_state="expanded",
)

from growth_agent.config import PROJECT_ROOT  # noqa: E402
from growth_agent.db import DatabaseBusyError  # noqa: E402
from growth_agent.db.migrations import SchemaVersionError  # noqa: E402
from growth_agent.ui import components as ui  # noqa: E402
from growth_agent.ui import navigation  # noqa: E402
from growth_agent.ui.context import current_user, get_context  # noqa: E402
from growth_agent.ui.pages import auth, onboarding  # noqa: E402

logger = logging.getLogger("growth_agent.app")


def _fatal(message: str) -> None:
    st.error(message)
    st.stop()


def main() -> None:
    st.logo(str(PROJECT_ROOT / "assets" / "logo.svg"), size="large",
            icon_image=str(PROJECT_ROOT / "assets" / "logo-icon.svg"))
    try:
        if auth.handle_oauth_callback():
            st.rerun()
        user = current_user()
        if user is None:
            auth.render()
            return
        if not user.onboarding_done:
            onboarding.render(user)
            return
        ctx = get_context()
    except DatabaseBusyError as exc:
        _fatal(exc.user_message)
        return
    except SchemaVersionError as exc:
        _fatal(str(exc))
        return
    except Exception:  # erro inesperado ao abrir os dados: mensagem útil, detalhe no log
        logger.exception("Falha ao iniciar a aplicação")
        if os.environ.get("GROWTH_AGENT_DEBUG") == "1":
            raise
        _fatal("Não foi possível abrir os dados da aplicação. Verifica se tens permissões na pasta de dados e "
               "consulta o ficheiro app.log para mais detalhes.")
        return

    pages = navigation.build_pages()
    page = st.navigation(pages, position="sidebar", expanded=True)
    if st.session_state.pop(onboarding.GO_PROFILE_KEY, False):
        navigation.go("perfil")
    ui.sidebar(ctx)
    try:
        page.run()
    except DatabaseBusyError as exc:
        st.error(exc.user_message)
    except Exception:
        logger.exception("Erro inesperado na página %s", page.url_path)
        if os.environ.get("GROWTH_AGENT_DEBUG") == "1":
            raise
        st.error("Ocorreu um erro inesperado. Nada foi perdido do que estava guardado; tenta novamente. "
                 "O detalhe técnico foi registado no ficheiro app.log.")


main()
