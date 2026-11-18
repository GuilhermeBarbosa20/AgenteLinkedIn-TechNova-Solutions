"""Ponto de entrada da aplicação Streamlit.

Executar com:  streamlit run app.py
"""

from __future__ import annotations

import logging
import os

import streamlit as st

st.set_page_config(
    page_title="LinkedIn AI Growth Agent",
    page_icon=":material/trending_up:",
    layout="wide",
    initial_sidebar_state="expanded",
)

from growth_agent.config import PROJECT_ROOT  # noqa: E402
from growth_agent.db import DatabaseBusyError  # noqa: E402
from growth_agent.db.migrations import SchemaVersionError  # noqa: E402
from growth_agent.ui import components as ui  # noqa: E402
from growth_agent.ui import navigation  # noqa: E402
from growth_agent.ui.context import get_context, get_store  # noqa: E402
from growth_agent.ui.pages import onboarding  # noqa: E402

logger = logging.getLogger("growth_agent.app")


def main() -> None:
    st.logo(str(PROJECT_ROOT / "assets" / "logo.svg"), size="large",
            icon_image=str(PROJECT_ROOT / "assets" / "logo-icon.svg"))
    try:
        ctx = get_context()
    except DatabaseBusyError as exc:
        st.error(exc.user_message)
        st.stop()
    except SchemaVersionError as exc:
        st.error(str(exc))
        st.stop()
    except Exception:  # erro inesperado ao abrir os dados: mensagem útil, detalhe no log
        logger.exception("Falha ao iniciar a aplicação")
        st.error("Não foi possível abrir os dados da aplicação. Verifica se tens permissões na pasta de dados e "
                 "consulta o ficheiro app.log para mais detalhes.")
        st.stop()

    if ctx is None:
        onboarding.render(get_store())
        return

    pages = navigation.build_pages()
    page = st.navigation(pages, position="sidebar", expanded=True)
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
