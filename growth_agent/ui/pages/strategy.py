"""Página: Estratégia de marketing com IA."""

from __future__ import annotations

from dataclasses import asdict

import streamlit as st

from growth_agent.ai.engine import Origin, StructuredResult
from growth_agent.schemas.ai_outputs import STRATEGY_SECTIONS, MarketingStrategyOutput, StrategyItem
from growth_agent.ui import components as ui
from growth_agent.ui.context import AppContext, require_context
from growth_agent.utils.dates import format_datetime

PREVIEW_KEY = "strategy_preview"


def _item_card(item: StrategyItem) -> None:
    with st.container(border=True):
        head, tag = st.columns([4, 2])
        head.markdown(f"**{item.title}**")
        with tag:
            if item.origin == "perfil":
                ui.badge("Facto do perfil", "blue", ":material/fact_check:")
            else:
                ui.badge("Recomendação da IA", "violet", ":material/lightbulb:")
        ui.safe_markdown(item.description)
        st.caption(f":material/target: Objetivo: {item.objective}")


def render_strategy(data: MarketingStrategyOutput) -> None:
    for field, title, is_list in STRATEGY_SECTIONS:
        st.markdown(f"#### {title}")
        value = getattr(data, field)
        items = value if is_list else [value]
        cols = st.columns(2 if len(items) > 1 else 1)
        for i, item in enumerate(items):
            with cols[i % len(cols)]:
                _item_card(item)
    if data.limitations:
        st.markdown("#### Limitações desta estratégia")
        for limitation in data.limitations:
            st.warning(limitation, icon=":material/info:")


def _generate(ctx: AppContext) -> None:
    ok, result = ui.run_action(ctx, lambda: ctx.services.strategy.generate(ctx.engine),
                               spinner=ui.ai_spinner_text(ctx, "A gerar a estratégia"))
    if ok:
        st.session_state[PREVIEW_KEY] = {"data": result.data.model_dump(mode="json"), "origin": asdict(result.origin)}
        st.rerun()


def render() -> None:
    ctx = require_context()
    sv = ctx.services
    ui.page_header("Estratégia IA", "Proposta de estratégia de conteúdos para o LinkedIn, baseada apenas no perfil "
                                    "empresarial. Os factos do perfil distinguem-se das recomendações da IA.")
    ui.require_profile(ctx)

    preview = st.session_state.get(PREVIEW_KEY)
    if st.button("Gerar nova estratégia", type="primary", icon=":material/auto_awesome:", disabled=preview is not None):
        _generate(ctx)

    if preview is not None:
        origin = Origin(**preview["origin"])
        data = MarketingStrategyOutput.model_validate(preview["data"])
        with st.container(border=True):
            st.markdown("### Pré-visualização — ainda não guardada")
            ui.origin_caption(origin)
            row = st.container(horizontal=True)
            if row.button("Guardar e ativar", type="primary", icon=":material/save:"):
                ok, row = ui.run_action(ctx, lambda: sv.strategy.save(StructuredResult(data, origin), activate=True))
                if ok:
                    st.session_state.pop(PREVIEW_KEY, None)
                    ui.flash(f"Estratégia guardada como versão {row.version} e ativada. Os pilares já estão disponíveis "
                             "no Criador de conteúdos.")
                    st.rerun()
            if row.button("Descartar", icon=":material/delete:"):
                st.session_state.pop(PREVIEW_KEY, None)
                st.rerun()
            ui.feedback_widget(ctx, origin.generation_id, "strategy")
            for warning in sv.strategy.quality(data).warnings:
                st.warning(warning.message, icon=":material/rule:")
            render_strategy(data)
        return

    versions = sv.strategy.versions()
    if not versions:
        ui.empty_state("Ainda não há estratégia",
                       "Gera uma primeira proposta. Podes rever, guardar e voltar a gerar quantas vezes quiseres.",
                       icon=":material/insights:")
        return

    labels = {v.id: f"Versão {v.version} · {format_datetime(v.created_at)}{' · ativa' if v.is_active else ''}"
              for v in versions}
    active = next((v for v in versions if v.is_active), versions[0])
    selected_id = st.selectbox("Versão", list(labels), index=list(labels).index(active.id),
                               format_func=lambda i: labels[i])
    selected = next(v for v in versions if v.id == selected_id)
    row = st.container(horizontal=True)
    if not selected.is_active and row.button("Ativar esta versão", icon=":material/check:"):
        ok, _ = ui.run_action(ctx, lambda: sv.strategy.activate(selected.id))
        if ok:
            ui.flash(f"Versão {selected.version} ativada.")
            st.rerun()
    if row.button("Eliminar versão", icon=":material/delete:"):
        _confirm_delete(ctx, selected.id, selected.version)
    ui.stored_origin_caption(selected.provider, selected.model)
    render_strategy(sv.strategy.parse(selected))


@st.dialog("Eliminar versão da estratégia")
def _confirm_delete(ctx: AppContext, strategy_id: int, version: int) -> None:
    st.write(f"Tens a certeza de que queres eliminar a versão {version}? Esta ação não pode ser anulada.")
    c1, c2 = st.columns(2)
    if c1.button("Eliminar", type="primary"):
        ok, _ = ui.run_action(ctx, lambda: ctx.services.strategy.delete(strategy_id))
        if ok:
            ui.flash(f"Versão {version} eliminada.")
            st.rerun()
    if c2.button("Cancelar"):
        st.rerun()
