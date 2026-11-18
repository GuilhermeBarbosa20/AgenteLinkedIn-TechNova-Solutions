"""Página: Perfil empresarial."""

from __future__ import annotations

import streamlit as st

from growth_agent.constants import (
    COMPANY_SIZE_LABELS,
    COMPANY_SIZE_ORDER,
    DEFAULT_DECISION_ROLES,
    POST_LANGUAGES,
    REGIONS,
    SECTORS,
    TONES,
)
from growth_agent.ui import components as ui
from growth_agent.ui.context import require_context


def _options(base: list[str], current: list[str]) -> list[str]:
    return base + [v for v in current if v not in base]


def _index(options: list[str], value: str | None) -> int:
    return options.index(value) if value in options else 0


def render() -> None:
    ctx = require_context()
    sv = ctx.services
    ui.page_header("Perfil empresarial", "Estes dados são o contexto de todas as recomendações da IA e os critérios "
                                         "do Lead Scoring. Só precisas de os introduzir uma vez.")
    profile = sv.profile.get()
    pct, missing = sv.profile.completeness(profile)
    st.progress(pct / 100, text=f"Perfil {pct}% completo")
    if profile is not None and missing:
        st.caption("Campos opcionais por preencher (menos contexto significa recomendações menos específicas): "
                   + ", ".join(missing))
    if ctx.is_demo_workspace:
        st.info("Estás no espaço de demonstração: a TechNova Solutions é uma empresa fictícia.", icon=":material/science:")

    p = profile
    sectors_current = list(p.target_sectors) if p else []
    roles_current = list(p.target_roles) if p else []
    regions_current = list(p.target_regions) if p else []

    with st.form("profile_form", border=True):
        st.markdown("#### Empresa")
        c1, c2 = st.columns(2)
        name = c1.text_input("Nome da empresa *", value=p.name if p else "", max_chars=120)
        sector_options = _options(SECTORS, [p.sector] if p else [])
        sector = c2.selectbox("Setor de atividade *", sector_options, index=_index(sector_options, p.sector if p else None),
                              accept_new_options=True, help="Escolhe da lista ou escreve outro setor.")
        description = st.text_area("Descrição do negócio *", value=p.description if p else "", max_chars=2000,
                                   help="Pelo menos 20 caracteres.")
        products = st.text_area("Produtos e serviços *", value=p.products_services if p else "", max_chars=2000,
                                help="Separa por ponto e vírgula ou por linhas.")
        c1, c2 = st.columns(2)
        value_prop = c1.text_area("Proposta de valor", value=p.value_proposition if p else "", max_chars=1000)
        advantages = c2.text_area("Principais vantagens competitivas", value=p.competitive_advantages if p else "",
                                  max_chars=1500)

        st.markdown("#### Mercado e cliente ideal")
        st.caption("Os campos abaixo definem os critérios determinísticos do Lead Scoring.")
        c1, c2 = st.columns(2)
        market = c1.text_input("Mercado geográfico *", value=p.geographic_market if p else "", max_chars=300)
        audience = c2.text_input("Público-alvo *", value=p.target_audience if p else "", max_chars=1000)
        c1, c2 = st.columns(2)
        target_sectors = ui.multiselect(c1, "Setores-alvo *", _options(SECTORS, sectors_current), default=sectors_current,
                                        accept_new_options=True)
        target_sizes = ui.multiselect(c2, "Dimensão das empresas pretendidas *", [s.value for s in COMPANY_SIZE_ORDER],
                                      default=list(p.target_sizes) if p else [],
                                      format_func=lambda v: COMPANY_SIZE_LABELS.get(v, v))
        c1, c2 = st.columns(2)
        target_regions = ui.multiselect(c1, "Regiões-alvo *", _options(REGIONS, regions_current), default=regions_current,
                                        accept_new_options=True,
                                        help="As localizações dos potenciais clientes são associadas a regiões pelo distrito.")
        target_roles = ui.multiselect(c2, "Cargos dos decisores *", _options(DEFAULT_DECISION_ROLES, roles_current),
                                      default=roles_current, accept_new_options=True)
        pains = st.text_area("Principais problemas dos clientes", value=p.customer_pains if p else "", max_chars=1500,
                             help="Usados para avaliar o critério «Necessidades» do Lead Scoring.")

        st.markdown("#### Comunicação e objetivos")
        goals = st.text_area("Objetivos comerciais", value=p.commercial_goals if p else "", max_chars=1000)
        c1, c2, c3 = st.columns(3)
        tone_options = _options(TONES, [p.tone] if p else [])
        tone = c1.selectbox("Tom de comunicação", tone_options, index=_index(tone_options, p.tone if p else None))
        language = c2.selectbox("Idioma das publicações", POST_LANGUAGES,
                                index=_index(POST_LANGUAGES, p.post_language if p else None),
                                help="A interface mantém-se sempre em português de Portugal.")
        competitors = c3.text_input("Principais concorrentes (opcional)", value=p.competitors if p else "",
                                    max_chars=800)
        submitted = st.form_submit_button("Guardar perfil", type="primary", icon=":material/save:")

    if submitted:
        data = {
            "name": name, "sector": sector or "", "description": description, "products_services": products,
            "value_proposition": value_prop, "competitive_advantages": advantages, "geographic_market": market,
            "target_audience": audience, "target_sectors": target_sectors, "target_sizes": target_sizes,
            "target_regions": target_regions, "target_roles": target_roles, "commercial_goals": goals,
            "tone": tone or "Profissional", "post_language": language or POST_LANGUAGES[0],
            "customer_pains": pains, "competitors": competitors,
        }
        ok, _ = ui.run_action(ctx, lambda: sv.profile.save(data))
        if ok:
            rescored = 0
            if sv.prospects.count():
                ok_rescore, rescored = ui.run_action(ctx, sv.prospects.rescore_all)
            message = "Perfil guardado."
            if rescored:
                message += f" As pontuações de {rescored} potenciais clientes foram recalculadas com o novo perfil."
            ui.flash(message)
            st.rerun()

    st.caption("* Campo obrigatório. Os dados ficam guardados apenas neste computador.")
