"""Primeiro acesso de uma conta: demonstração, configuração manual (pessoal ou empresa) ou importação do LinkedIn."""

from __future__ import annotations

import streamlit as st

from growth_agent.accounts.models import UserAccount
from growth_agent.constants import Workspace
from growth_agent.linkedin.export_import import parse_analytics_file, parse_export_zip
from growth_agent.linkedin.oauth import LinkedInSettings
from growth_agent.services.container import build_services
from growth_agent.services.errors import DomainError
from growth_agent.services.linkedin_data_service import LinkedInDataService
from growth_agent.ui import components as ui
from growth_agent.ui.context import end_session, get_accounts, user_database

PREFILL_KEY = "profile_prefill"
GO_PROFILE_KEY = "go_to_profile"
PROFILE_TYPES = {"person": "Perfil pessoal (profissional)", "company": "Perfil de empresa"}


def _finish(user: UserAccount, workspace: Workspace, profile_type: str | None, *, go_profile: bool) -> None:
    get_accounts().complete_onboarding(user.id, workspace=workspace, profile_type=profile_type)
    if go_profile:
        st.session_state[GO_PROFILE_KEY] = True
    st.rerun()


def _import(user: UserAccount, profile_type: str, zip_file, analytics_file) -> None:  # noqa: ANN001
    try:
        export = parse_export_zip(zip_file.getvalue())
        analytics = parse_analytics_file(analytics_file.getvalue(), analytics_file.name) if analytics_file else None
    except DomainError as exc:
        st.error(exc.user_message)
        return
    services = build_services(user_database(user.id, Workspace.REAL))
    report = services.linkedin.import_export(export)
    if analytics is not None:
        services.linkedin.import_analytics(analytics)
    st.session_state[PREFILL_KEY] = LinkedInDataService.profile_prefill(export, profile_type)
    ui.flash(f"Importação concluída: {report.connections_added} ligações e {report.posts_added} publicações. "
             "Revê e completa o perfil pré-preenchido (os campos de cliente ideal não vêm do LinkedIn).", "success")
    for warning in report.warnings:
        ui.flash(warning, "warning")
    _finish(user, Workspace.REAL, profile_type, go_profile=True)


def render(user: UserAccount) -> None:
    ui.show_flash()
    head, out = st.columns([5, 1], vertical_alignment="center")
    head.title(f"Olá, {user.display_name.split()[0]}!")
    if out.button("Terminar sessão", icon=":material/logout:"):
        end_session()
        st.rerun()
    st.markdown("Como queres começar? Podes mudar mais tarde nas Definições.")

    c1, c2, c3 = st.columns(3, gap="medium")
    with c1, st.container(border=True):
        st.markdown("### :material/edit_note: Configurar manualmente")
        st.write("Preenches o teu perfil — pessoal (para procurar trabalho, clientes ou rede) ou de empresa. Tudo "
                 "o resto (estratégia, publicações, rede) é feito com base nele.")
        profile_type = st.radio("Tipo de perfil", list(PROFILE_TYPES), format_func=PROFILE_TYPES.get,
                                key="onb_manual_type")
        if st.button("Configurar o meu perfil", type="primary", icon=":material/arrow_forward:", width="stretch"):
            _finish(user, Workspace.REAL, profile_type, go_profile=True)

    with c2, st.container(border=True):
        st.markdown("### :material/upload_file: Importar do LinkedIn")
        st.write("Carrega os ficheiros oficiais que o LinkedIn te deixa descarregar. A aplicação pré-preenche o "
                 "perfil e importa as tuas publicações, estatísticas e ligações.")
        with st.popover("Como obter os ficheiros", icon=":material/help:"):
            st.markdown(
                "1. **Arquivo de dados (ZIP):** LinkedIn → Eu → Definições e privacidade → Privacidade dos dados → "
                "«Obter uma cópia dos seus dados». O LinkedIn envia-te o ficheiro por email.\n"
                "2. **Estatísticas (XLSX, opcional):** o teu perfil → Análises → Impressões das publicações → "
                "Exportar.\n\nOs nomes dos menus podem variar ligeiramente."
            )
        import_type = st.radio("Tipo de perfil", list(PROFILE_TYPES), format_func=PROFILE_TYPES.get,
                               key="onb_import_type")
        zip_file = st.file_uploader("Arquivo de dados (ZIP)", type=["zip"], key="onb_zip")
        analytics_file = st.file_uploader("Estatísticas (XLSX ou CSV, opcional)", type=["xlsx", "csv"],
                                          key="onb_xlsx")
        own = st.checkbox("São os meus próprios dados, descarregados por mim do LinkedIn.", key="onb_own")
        if st.button("Importar e continuar", type="primary", icon=":material/arrow_forward:", width="stretch",
                     disabled=not (zip_file and own)):
            with st.spinner("A importar…"):
                _import(user, import_type, zip_file, analytics_file)

    with c3, st.container(border=True):
        st.markdown("### :material/science: Explorar a demonstração")
        st.write("Empresa **fictícia** TechNova Solutions com dados de exemplo em todos os módulos, incluindo "
                 "publicações e ligações do LinkedIn inventadas para demonstração.")
        st.caption("Todos os dados de demonstração são fictícios e estão sempre identificados como tal.")
        if st.button("Explorar a demonstração", icon=":material/play_arrow:", width="stretch"):
            _finish(user, Workspace.DEMO, "company", go_profile=False)

    if LinkedInSettings.from_env().configured:
        st.caption(":material/link: Podes ligar o LinkedIn (para publicar diretamente) em Definições → Conta.")
