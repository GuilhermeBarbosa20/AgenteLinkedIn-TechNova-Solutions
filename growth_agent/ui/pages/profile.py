"""Página: Perfil (pessoal ou de empresa)."""

from __future__ import annotations

from typing import Any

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
from growth_agent.schemas.inputs import profile_labels
from growth_agent.ui import components as ui
from growth_agent.ui.context import require_context
from growth_agent.ui.pages.onboarding import PREFILL_KEY, PROFILE_TYPES

PERSON_ROLES = ["Recrutador", "Responsável de Recursos Humanos", "Diretor de Operações", "Diretor de Informática",
                "Diretor-Geral", "Fundador"]


def _options(base: list[str], current: list[str]) -> list[str]:
    return base + [v for v in current if v and v not in base]


def _index(options: list[str], value: str | None) -> int:
    return options.index(value) if value in options else 0


def _defaults(profile, prefill: dict[str, Any]) -> dict[str, Any]:  # noqa: ANN001
    fields = ["name", "headline", "sector", "description", "products_services", "value_proposition",
              "competitive_advantages", "geographic_market", "target_audience", "commercial_goals", "tone",
              "post_language", "customer_pains", "competitors"]
    lists = ["skills", "target_sectors", "target_sizes", "target_regions", "target_roles"]
    data: dict[str, Any] = {f: (getattr(profile, f) if profile else "") or "" for f in fields}
    data.update({f: list(getattr(profile, f) or []) if profile else [] for f in lists})
    for key, value in prefill.items():  # o pré-preenchimento só ocupa campos vazios
        if value and not data.get(key):
            data[key] = value
    return data


def render() -> None:
    ctx = require_context()
    sv = ctx.services
    profile = sv.profile.get()
    prefill = st.session_state.get(PREFILL_KEY) or {}
    ui.page_header("Perfil", "Estes dados são o contexto de todas as recomendações da IA, da análise do LinkedIn e "
                             "dos critérios de qualificação. Só precisas de os introduzir uma vez.")
    if prefill and profile is None:
        st.info("Alguns campos foram pré-preenchidos a partir do teu arquivo do LinkedIn. Revê-os e completa os "
                "restantes antes de guardar.", icon=":material/upload_file:")
    if ctx.is_demo_workspace:
        st.info("Estás no espaço de demonstração: a TechNova Solutions é uma empresa fictícia.", icon=":material/science:")

    default_type = (profile.profile_type if profile else None) or prefill.get("profile_type") or \
        ctx.user.profile_type or "company"
    types = list(PROFILE_TYPES)
    profile_type = st.radio("Tipo de perfil", types, index=types.index(default_type), format_func=PROFILE_TYPES.get,
                            horizontal=True, key="prof_type")
    person = profile_type == "person"
    labels = profile_labels(profile_type)

    pct, missing = sv.profile.completeness(profile)
    st.progress(pct / 100, text=f"Perfil {pct}% completo")
    if profile is not None and missing:
        st.caption("Campos por preencher (menos contexto significa recomendações menos específicas): "
                   + ", ".join(missing))

    d = _defaults(profile, prefill)
    req = " *"
    with st.form("profile_form", border=True):
        st.markdown("#### " + ("Sobre ti" if person else "Empresa"))
        c1, c2 = st.columns(2)
        name = c1.text_input(labels["name"] + req, value=d["name"], max_chars=120)
        sector_options = _options(SECTORS, [d["sector"]])
        sector = c2.selectbox(labels["sector"] + req, sector_options,
                              index=sector_options.index(d["sector"]) if d["sector"] in sector_options else None,
                              accept_new_options=True, placeholder="Escolhe da lista ou escreve",
                              help="Escolhe da lista ou escreve outro.")
        headline, skills = "", []
        if person:
            headline = st.text_input(labels["headline"], value=d["headline"], max_chars=220,
                                     placeholder="Ex.: Engenheira de dados | Automatização de processos")
            skills = ui.multiselect(st, labels["skills"], _options([], d["skills"]), default=d["skills"],
                                    accept_new_options=True, help="Escreve e carrega em Enter para acrescentar.")
        description = st.text_area(labels["description"] + req, value=d["description"], max_chars=2000,
                                   help="Pelo menos 20 caracteres.")
        products = st.text_area(labels["products_services"] + req, value=d["products_services"], max_chars=2000,
                                help="Separa por ponto e vírgula ou por linhas.")
        c1, c2 = st.columns(2)
        value_prop = c1.text_area(labels["value_proposition"], value=d["value_proposition"], max_chars=1000)
        advantages = c2.text_area(labels["competitive_advantages"], value=d["competitive_advantages"], max_chars=1500)

        st.markdown("#### " + ("Objetivos e oportunidades" if person else "Mercado e cliente ideal"))
        st.caption("Estes campos orientam a qualificação de potenciais clientes e a ordenação da tua rede.")
        c1, c2 = st.columns(2)
        market = c1.text_input(labels["geographic_market"] + req, value=d["geographic_market"], max_chars=300)
        audience = c2.text_input(labels["target_audience"] + req, value=d["target_audience"], max_chars=1000,
                                 placeholder="Ex.: recrutadores e diretores de empresas industriais" if person else "")
        c1, c2 = st.columns(2)
        target_sectors = ui.multiselect(c1, labels["target_sectors"] + req, _options(SECTORS, d["target_sectors"]),
                                        default=d["target_sectors"], accept_new_options=True)
        target_sizes = ui.multiselect(c2, labels["target_sizes"] + ("" if person else req),
                                      [s.value for s in COMPANY_SIZE_ORDER], default=d["target_sizes"],
                                      format_func=lambda v: COMPANY_SIZE_LABELS.get(v, v))
        c1, c2 = st.columns(2)
        target_regions = ui.multiselect(c1, labels["target_regions"] + req, _options(REGIONS, d["target_regions"]),
                                        default=d["target_regions"], accept_new_options=True,
                                        help="As localizações são associadas a regiões pelo distrito.")
        role_options = PERSON_ROLES if person else DEFAULT_DECISION_ROLES
        target_roles = ui.multiselect(c2, labels["target_roles"] + ("" if person else req),
                                      _options(role_options, d["target_roles"]), default=d["target_roles"],
                                      accept_new_options=True)
        pains = st.text_area(labels["customer_pains"], value=d["customer_pains"], max_chars=1500,
                             help="Usados para avaliar o critério «Necessidades» da qualificação.")

        st.markdown("#### Comunicação")
        goals = st.text_area(labels["commercial_goals"], value=d["commercial_goals"], max_chars=1000,
                             placeholder="Ex.: encontrar uma posição em análise de dados no Porto" if person else "")
        c1, c2, c3 = st.columns(3)
        tone_options = _options(TONES, [d["tone"]])
        tone = c1.selectbox("Tom de comunicação", tone_options, index=_index(tone_options, d["tone"]))
        language = c2.selectbox("Idioma das publicações", POST_LANGUAGES, index=_index(POST_LANGUAGES, d["post_language"]),
                                help="A interface mantém-se sempre em português de Portugal.")
        competitors = c3.text_input(labels["competitors"] + " (opcional)", value=d["competitors"], max_chars=800)
        submitted = st.form_submit_button("Guardar perfil", type="primary", icon=":material/save:")

    if submitted:
        data = {
            "profile_type": profile_type, "headline": headline, "skills": skills,
            "name": name, "sector": sector or "", "description": description, "products_services": products,
            "value_proposition": value_prop, "competitive_advantages": advantages, "geographic_market": market,
            "target_audience": audience, "target_sectors": target_sectors, "target_sizes": target_sizes,
            "target_regions": target_regions, "target_roles": target_roles, "commercial_goals": goals,
            "tone": tone or "Profissional", "post_language": language or POST_LANGUAGES[0],
            "customer_pains": pains, "competitors": competitors,
        }
        ok, _ = ui.run_action(ctx, lambda: sv.profile.save(data))
        if ok:
            st.session_state.pop(PREFILL_KEY, None)
            rescored = 0
            if sv.prospects.count():
                _ok, rescored = ui.run_action(ctx, sv.prospects.rescore_all)
            message = "Perfil guardado."
            if rescored:
                message += f" As pontuações de {rescored} potenciais clientes foram recalculadas com o novo perfil."
            ui.flash(message)
            st.rerun()

    st.caption("* Campo obrigatório. Os dados ficam guardados apenas neste computador.")
