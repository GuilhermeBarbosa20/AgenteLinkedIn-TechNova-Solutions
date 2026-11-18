"""Página: CRM comercial (Kanban, tabela e detalhe da oportunidade)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from growth_agent.constants import (
    ACTIVE_STAGES,
    INTERACTION_LABELS,
    LOST_REASONS,
    STAGE_LABELS,
    STAGE_ORDER,
    InteractionKind,
    OpportunityStage,
)
from growth_agent.services.crm_service import OpportunityRow
from growth_agent.ui import components as ui
from growth_agent.ui import navigation
from growth_agent.ui.context import AppContext, require_context
from growth_agent.utils.dates import format_date, format_datetime, today_local

SELECTED_KEY = "crm_selected"


def _open(opportunity_id: int) -> None:
    st.session_state[SELECTED_KEY] = opportunity_id


def _money(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{value:,.0f} €".replace(",", " ")


def _move(ctx: AppContext, opportunity_id: int, direction: int) -> None:
    ok, opp = ui.run_action(ctx, lambda: ctx.services.crm.move(opportunity_id, direction))
    if ok:
        ui.flash(f"Oportunidade movida para «{STAGE_LABELS[opp.stage]}».")


def _card(ctx: AppContext, row: OpportunityRow) -> None:
    with st.container(border=True):
        st.markdown(f"**{row.company_name}**")
        st.caption(f"{row.contact_name or 'Sem contacto'} · {row.contact_role or '—'}")
        if row.score is not None:
            st.caption(f"Pontuação {row.score}/100")
        if row.next_action:
            st.caption(f":material/arrow_forward: {row.next_action}")
        if row.follow_up_date:
            date_text = format_date(row.follow_up_date)
            st.markdown(f":red[:material/alarm: {date_text} (em atraso)]" if row.overdue
                        else f":gray[:material/event: {date_text}]")
        buttons = st.container(horizontal=True, gap="small")
        buttons.button("", icon=":material/chevron_left:", key=f"crm_prev_{row.id}", help="Fase anterior",
                       disabled=row.stage == OpportunityStage.IDENTIFIED, on_click=_move, args=(ctx, row.id, -1))
        buttons.button("", icon=":material/chevron_right:", key=f"crm_next_{row.id}", help="Fase seguinte",
                       on_click=_move, args=(ctx, row.id, 1))
        buttons.button("Abrir", key=f"crm_open_{row.id}", type="tertiary", on_click=_open, args=(row.id,))


def _kanban(ctx: AppContext, rows: list[OpportunityRow]) -> None:
    cols = st.columns(len(ACTIVE_STAGES))
    for col, stage in zip(cols, ACTIVE_STAGES, strict=True):
        stage_rows = [r for r in rows if r.stage == stage]
        with col:
            st.markdown(f"**{STAGE_LABELS[stage]}** · {len(stage_rows)}")
            if not stage_rows:
                st.caption("—")
            for row in stage_rows:
                _card(ctx, row)
    closed = [r for r in rows if r.stage not in ACTIVE_STAGES]
    with st.expander(f"Fechadas ({len(closed)})", icon=":material/inventory_2:"):
        c1, c2 = st.columns(2)
        for col, stage in ((c1, OpportunityStage.WON), (c2, OpportunityStage.LOST)):
            with col:
                st.markdown(f"**{STAGE_LABELS[stage]}**")
                for r in [r for r in closed if r.stage == stage]:
                    line = f"{r.company_name} · {_money(r.estimated_value)}" if stage == OpportunityStage.WON else \
                        f"{r.company_name} · {r.lost_reason or 'sem motivo'}"
                    st.button(line, key=f"crm_closed_{r.id}", type="tertiary", on_click=_open, args=(r.id,))
    st.caption("Usa as setas para mudar de fase. Para marcar como «Perdido» abre a oportunidade (o motivo é obrigatório).")


def _table(rows: list[OpportunityRow]) -> None:
    if not rows:
        st.caption("Sem oportunidades para os filtros escolhidos.")
        return
    df = pd.DataFrame([{
        "id": r.id, "Empresa": r.company_name, "Fase": STAGE_LABELS[r.stage], "Pontuação": r.score,
        "Contacto": r.contact_name or "—", "Cargo": r.contact_role or "—", "Setor": r.sector or "—",
        "Próxima ação": r.next_action or "—", "Seguimento": format_date(r.follow_up_date),
        "Em atraso": "Sim" if r.overdue else "", "Última interação": format_date(r.last_interaction),
        "Valor estimado": _money(r.estimated_value),
    } for r in rows])
    ids = [r.id for r in rows]

    def on_select() -> None:
        state = st.session_state.get("crm_table")
        selected = state.selection.rows if state is not None else []
        if selected:
            _open(ids[selected[0]])

    st.dataframe(df, hide_index=True, column_config={"id": None}, on_select=on_select, selection_mode="single-row",
                 key="crm_table")


@st.dialog("Eliminar oportunidade")
def _confirm_delete(ctx: AppContext, opportunity_id: int, name: str) -> None:
    st.write(f"Vais eliminar a oportunidade de «{name}» e o respetivo histórico de alterações. O potencial cliente e as "
             "interações mantêm-se. Esta ação não pode ser anulada.")
    c1, c2 = st.columns(2)
    if c1.button("Eliminar definitivamente", type="primary"):
        ok, _ = ui.run_action(ctx, lambda: ctx.services.crm.delete(opportunity_id))
        if ok:
            st.session_state.pop(SELECTED_KEY, None)
            ui.flash("Oportunidade eliminada.")
            st.rerun()
    if c2.button("Cancelar"):
        st.rerun()


def _detail(ctx: AppContext, opportunity_id: int) -> None:
    sv = ctx.services
    try:
        opp = sv.crm.get(opportunity_id)
    except Exception:  # noqa: BLE001 — pode ter sido eliminada noutra ação
        st.session_state.pop(SELECTED_KEY, None)
        return
    prospect = sv.prospects.get(opp.prospect_id)
    with st.container(border=True):
        head, close = st.columns([6, 1])
        head.markdown(f"### {prospect.company_name}")
        if close.button("Fechar", key="crm_close"):
            st.session_state.pop(SELECTED_KEY, None)
            st.rerun()
        ui.badge(STAGE_LABELS[opp.stage], "green" if opp.stage == OpportunityStage.WON else
                 "red" if opp.stage == OpportunityStage.LOST else "blue")
        st.caption(f"{prospect.contact_name or 'Sem contacto'} · {prospect.contact_role or '—'} · "
                   f"{prospect.sector or 'setor não indicado'}")
        left, right = st.columns([3, 2], gap="large")
        with left:
            with st.form(f"crm_details_{opp.id}"):
                next_action = st.text_input("Próxima ação", value=opp.next_action, max_chars=300)
                c1, c2 = st.columns(2)
                follow = c1.date_input("Data de seguimento", value=opp.follow_up_date, format="DD/MM/YYYY")
                value = c2.number_input("Valor estimado (€)", min_value=0.0, step=500.0,
                                        value=float(opp.estimated_value) if opp.estimated_value is not None else None,
                                        placeholder="Opcional")
                notes = st.text_area("Notas", value=opp.notes, height=120)
                if st.form_submit_button("Guardar", type="primary", icon=":material/save:"):
                    ok, _ = ui.run_action(ctx, lambda: sv.crm.update_details(
                        opp.id, next_action=next_action, follow_up_date=follow, notes=notes,
                        estimated_value=float(value) if value is not None else None))
                    if ok:
                        ui.flash("Oportunidade atualizada.")
                        st.rerun()
            with st.container(border=True):
                st.markdown("**Mudar de fase**")
                c1, c2 = st.columns(2)
                target = c1.selectbox("Nova fase", STAGE_ORDER, index=STAGE_ORDER.index(OpportunityStage(opp.stage)),
                                      format_func=lambda v: STAGE_LABELS[v], key=f"crm_stage_{opp.id}")
                reason = ""
                if target == OpportunityStage.LOST:
                    choice = c2.selectbox("Motivo da perda *", LOST_REASONS, key=f"crm_reason_{opp.id}")
                    detail = st.text_input("Detalhe do motivo (opcional)", key=f"crm_reason_txt_{opp.id}", max_chars=200)
                    reason = f"{choice}: {detail}" if detail.strip() else choice
                if st.button("Aplicar fase", key=f"crm_apply_stage_{opp.id}", disabled=target == opp.stage):
                    ok, _ = ui.run_action(ctx, lambda: sv.crm.change_stage(opp.id, target, lost_reason=reason))
                    if ok:
                        ui.flash(f"Fase alterada para «{STAGE_LABELS[target]}».")
                        st.rerun()
        with right:
            st.markdown("**Interações**")
            with st.form(f"crm_interaction_{opp.id}", clear_on_submit=True):
                c1, c2 = st.columns(2)
                kind = c1.selectbox("Tipo", list(InteractionKind), format_func=lambda v: INTERACTION_LABELS[v])
                when = c2.date_input("Data", value=today_local(), max_value=today_local(), format="DD/MM/YYYY")
                summary = st.text_area("Resumo *", max_chars=2000, height=80)
                if st.form_submit_button("Registar interação", icon=":material/add_comment:"):
                    ok, _ = ui.run_action(ctx, lambda: sv.crm.add_interaction(
                        opp.prospect_id, kind=kind, occurred_on=when, summary=summary, opportunity_id=opp.id))
                    if ok:
                        ui.flash("Interação registada.")
                        st.rerun()
            interactions = list(reversed(sv.crm.interactions(opp.prospect_id)))
            if not interactions:
                st.caption("Ainda não há interações registadas.")
            for i in interactions[:12]:
                st.markdown(f"**{format_date(i.occurred_on)}** · {INTERACTION_LABELS.get(i.kind, i.kind)}")
                st.text(i.summary)
        with st.expander("Histórico de alterações", icon=":material/history:"):
            history = sv.crm.history(opp.id)
            st.dataframe(pd.DataFrame([{
                "Data": format_datetime(h.changed_at), "Campo": sv.crm.field_label(h.field),
                "Anterior": h.old_value, "Novo": h.new_value} for h in history]), hide_index=True)
        c1, c2, _ = st.columns([2, 2, 3])
        if c1.button("Preparar mensagem", icon=":material/mail:", key=f"crm_msg_{opp.id}"):
            st.session_state["msg_prospect_id"] = opp.prospect_id
            navigation.go("mensagens")
        if c2.button("Eliminar oportunidade", icon=":material/delete:", key=f"crm_delete_{opp.id}"):
            _confirm_delete(ctx, opp.id, prospect.company_name)


def _new_tab(ctx: AppContext) -> None:
    sv = ctx.services
    available = [r for r in sv.prospects.rows() if r.opportunity_stage not in ACTIVE_STAGES]
    st.markdown("**A partir de um potencial cliente existente**")
    if not available:
        st.caption("Todos os potenciais clientes já têm uma oportunidade ativa.")
    else:
        labels = {r.id: f"{r.company_name} — {r.score if r.score is not None else '—'}/100" for r in available}
        with st.form("crm_new_existing", clear_on_submit=True):
            prospect_id = st.selectbox("Potencial cliente", list(labels), format_func=lambda i: labels[i])
            c1, c2, c3 = st.columns(3)
            stage = c1.selectbox("Fase inicial", ACTIVE_STAGES, format_func=lambda v: STAGE_LABELS[v])
            follow = c2.date_input("Data de seguimento", value=None, format="DD/MM/YYYY")
            value = c3.number_input("Valor estimado (€)", min_value=0.0, step=500.0, value=None, placeholder="Opcional")
            next_action = st.text_input("Próxima ação", max_chars=300)
            if st.form_submit_button("Criar oportunidade", type="primary", icon=":material/add_task:"):
                ok, opp = ui.run_action(ctx, lambda: sv.crm.create(prospect_id, stage=stage, next_action=next_action,
                                                                   follow_up_date=follow, estimated_value=value))
                if ok:
                    _open(opp.id)
                    ui.flash("Oportunidade criada.")
                    st.rerun()
    st.markdown("**Para uma empresa nova**")
    with st.form("crm_new_company", clear_on_submit=True):
        c1, c2 = st.columns(2)
        name = c1.text_input("Nome da empresa *", max_chars=150)
        sector = c2.text_input("Setor", max_chars=120)
        c1, c2, c3 = st.columns(3)
        location = c1.text_input("Localização", max_chars=120)
        size = c2.text_input("Dimensão", max_chars=60, help="N.º de colaboradores ou escalão")
        role = c3.text_input("Cargo do contacto", max_chars=120)
        contact = st.text_input("Nome do contacto (opcional)", max_chars=120)
        needs = st.text_area("Necessidades identificadas", max_chars=1500)
        if st.form_submit_button("Criar empresa e oportunidade", icon=":material/domain_add:"):
            data = {"company_name": name, "sector": sector, "location": location, "size_raw": size,
                    "contact_role": role, "contact_name": contact, "needs": needs}
            ok, prospect = ui.run_action(ctx, lambda: sv.prospects.create(data))
            if ok:
                ok, opp = ui.run_action(ctx, lambda: sv.crm.create(prospect.id))
                if ok:
                    _open(opp.id)
                    ui.flash(f"«{prospect.company_name}» adicionada à prospeção e ao CRM.")
                    st.rerun()


def render() -> None:
    ctx = require_context()
    sv = ctx.services
    ui.page_header("CRM", "Acompanha as oportunidades comerciais. Funciona sem Internet e sem ligação ao LinkedIn.")
    all_rows = sv.crm.rows()
    active_rows = [r for r in all_rows if r.stage in ACTIVE_STAGES]
    m = st.columns(4)
    m[0].metric("Oportunidades ativas", len(active_rows), border=True)
    m[1].metric("Seguimentos em atraso", sum(1 for r in active_rows if r.overdue), border=True)
    m[2].metric("Valor estimado ativo", _money(sum(r.estimated_value or 0 for r in active_rows)), border=True)
    m[3].metric("Ganhas / perdidas", f"{sum(1 for r in all_rows if r.stage == OpportunityStage.WON)} / "
                                      f"{sum(1 for r in all_rows if r.stage == OpportunityStage.LOST)}", border=True)

    selected = st.session_state.get(SELECTED_KEY)
    if selected:
        _detail(ctx, selected)

    c1, c2, c3 = st.columns([3, 3, 2], vertical_alignment="bottom")
    search = c1.text_input("Pesquisar empresas", key="crm_search", placeholder="Empresa, contacto, notas…")
    sectors = ui.multiselect(c2, "Setor", sv.prospects.sectors(), key="crm_sectors")
    only_overdue = c3.toggle("Só em atraso", key="crm_overdue")
    rows = sv.crm.rows(search=search, sectors=sectors or None, only_overdue=only_overdue)

    if not all_rows:
        ui.empty_state("Ainda não há oportunidades",
                       "Cria uma oportunidade a partir de um potencial cliente qualificado (Prospeção B2B) ou no "
                       "separador «Nova oportunidade».", page="prospecao", link_label="Ir para a Prospeção B2B")
    tab_kanban, tab_table, tab_new = st.tabs(["Kanban", "Tabela", "Nova oportunidade"], key="crm_tabs")
    with tab_kanban:
        _kanban(ctx, rows)
    with tab_table:
        _table(rows)
    with tab_new:
        _new_tab(ctx)
