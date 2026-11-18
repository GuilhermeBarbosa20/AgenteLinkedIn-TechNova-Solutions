"""Primeiro arranque: escolher entre explorar a demonstração ou configurar a própria empresa."""

from __future__ import annotations

import streamlit as st

from growth_agent.config import ConfigStore
from growth_agent.constants import Workspace


def render(store: ConfigStore) -> None:
    st.title("LinkedIn AI Growth Agent")
    st.markdown("Marketing de conteúdos e prospeção B2B com IA local — **protótipo de produto** que funciona neste "
                "computador, sem custos e sem ligação ao LinkedIn.")
    st.write("")
    c1, c2 = st.columns(2, gap="large")
    with c1, st.container(border=True):
        st.markdown("### :material/science: Explorar a demonstração")
        st.write("Empresa **fictícia** TechNova Solutions, com perfil, estratégia, publicações, potenciais clientes, "
                 "mensagens e oportunidades de exemplo em todos os módulos.")
        st.caption("Todos os dados de demonstração são fictícios e estão sempre identificados como tal.")
        if st.button("Explorar a demonstração", type="primary", icon=":material/play_arrow:", width="stretch"):
            store.update(workspace=Workspace.DEMO)
            st.rerun()
    with c2, st.container(border=True):
        st.markdown("### :material/apartment: Configurar a minha empresa")
        st.write("Começa com um espaço vazio e preenche o perfil da tua empresa. Os dados ficam guardados apenas neste "
                 "computador, separados da demonstração.")
        st.caption("Podes alternar entre os dois espaços a qualquer momento nas Definições.")
        if st.button("Configurar a minha empresa", icon=":material/arrow_forward:", width="stretch"):
            store.update(workspace=Workspace.REAL)
            st.rerun()
    st.write("")
    with st.expander("O que esta aplicação faz — e o que não faz", icon=":material/info:"):
        st.markdown(
            "- **Faz:** estratégia de conteúdos, publicações, calendário editorial, importação e qualificação de "
            "potenciais clientes (Lead Scoring explicável), mensagens com aprovação humana, CRM e dashboard.\n"
            "- **Não faz:** publicar ou enviar mensagens automaticamente, recolher dados do LinkedIn, ou apresentar "
            "métricas do LinkedIn que não tenham sido introduzidas por ti.\n"
            "- **IA:** usa um modelo local (Ollama) quando disponível; caso contrário, um modo de demonstração com "
            "respostas predefinidas, claramente identificadas."
        )
