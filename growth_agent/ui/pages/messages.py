"""Página: Mensagens comerciais com aprovação humana obrigatória."""

from __future__ import annotations

from dataclasses import asdict

import streamlit as st

from growth_agent.constants import (
    APPROVAL_STATEMENT,
    INTERACTION_LABELS,
    MESSAGE_OBJECTIVES,
    MESSAGE_STATUS_COLORS,
    MESSAGE_STATUS_LABELS,
    MESSAGE_TRANSFORMS,
    MESSAGE_TYPE_LABELS,
    MESSAGE_TYPES_REQUIRING_HISTORY,
    STAGE_LABELS,
    TONES,
    AIMode,
    MessageStatus,
    MessageType,
)
from growth_agent.db.models import CommercialMessage
from growth_agent.services.message_service import validate_message_brief
from growth_agent.ui import components as ui
from growth_agent.ui import navigation
from growth_agent.ui.context import AppContext, require_context
from growth_agent.utils.dates import format_date, format_datetime, today_local

TEXT_KEY = "msg_text"
ORIGIN_KEY = "msg_origin"
BRIEF_KEY = "msg_brief"
ALTS_KEY = "msg_alternatives"


def _reset_draft() -> None:
    for key in (ORIGIN_KEY, BRIEF_KEY, ALTS_KEY):
        st.session_state.pop(key, None)
    st.session_state[TEXT_KEY] = ""


def _prospect_selector(ctx: AppContext) -> int | None:
    rows = ctx.services.prospects.rows()
    if not rows:
        ui.empty_state("Ainda não há potenciais clientes",
                       "As mensagens são preparadas para um potencial cliente concreto. Importa ou adiciona primeiro "
                       "uma empresa.", page="prospecao", link_label="Ir para a Prospeção B2B")
        return None
    ids = [r.id for r in rows]
    labels = {r.id: f"{r.company_name} — {r.score if r.score is not None else '—'}/100 · {r.qualification}" for r in rows}
    preselected = st.session_state.pop("msg_prospect_id", None)
    if preselected in ids:
        st.session_state["msg_prospect"] = preselected
        _reset_draft()
    if st.session_state.get("msg_prospect") not in ids:
        st.session_state["msg_prospect"] = ids[0]
    return st.selectbox("Potencial cliente", ids, format_func=lambda i: labels[i], key="msg_prospect",
                        on_change=_reset_draft)


def _context_card(ctx: AppContext, prospect_id: int) -> bool:
    sv = ctx.services
    prospect = sv.prospects.get(prospect_id)
    opp = sv.crm.active_for_prospect(prospect_id)
    interactions = sv.crm.interactions(prospect_id)
    has_history = sv.crm.has_contact_history(prospect_id)
    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        c1.markdown(f"**Contacto:** {prospect.contact_name or '—'}  \n**Cargo:** {prospect.contact_role or '—'}")
        c2.markdown(f"**Setor:** {prospect.sector or '—'}  \n**CRM:** {STAGE_LABELS[opp.stage] if opp else 'sem oportunidade'}")
        c3.markdown(f"**Interações registadas:** {len(interactions)}")
        st.markdown("**Necessidades identificadas:**")
        st.text(prospect.needs or "— (sem informação: a mensagem será mais genérica)")
        if interactions:
            with st.expander("Histórico de interações (usado como contexto)", icon=":material/history:"):
                for i in interactions:
                    st.markdown(f"- {format_date(i.occurred_on)} · {INTERACTION_LABELS.get(i.kind, i.kind)}")
                    st.text(i.summary)
        if not has_history:
            st.caption(":material/info: Sem contactos anteriores registados: só estão disponíveis tipos de mensagem que "
                       "não pressupõem um contacto prévio.")
    return has_history


def _brief_form(ctx: AppContext, has_history: bool) -> tuple[str | None, dict]:
    profile = ctx.services.profile.require()
    with st.form("msg_brief_form", border=True):
        types = list(MessageType)
        mtype = st.selectbox(
            "Tipo de mensagem", types, key="msg_type",
            format_func=lambda v: MESSAGE_TYPE_LABELS[v] + (" (requer contacto anterior)"
                                                            if v in MESSAGE_TYPES_REQUIRING_HISTORY and not has_history
                                                            else ""))
        objective = st.selectbox("Objetivo da abordagem", MESSAGE_OBJECTIVES, key="msg_objective")
        tone = st.selectbox("Tom", TONES, index=TONES.index(profile.tone) if profile.tone in TONES else 0, key="msg_tone")
        extra = st.text_area("Contexto adicional", key="msg_extra", max_chars=1500,
                             help="Ex.: a objeção recebida ou um facto verificado. Não acrescentes informação que não "
                                  "possas confirmar.")
        c1, c2 = st.columns(2)
        gen = c1.form_submit_button("Gerar mensagem", type="primary", icon=":material/auto_awesome:")
        alts = c2.form_submit_button("Gerar 3 alternativas", icon=":material/dynamic_feed:")
    action = "generate" if gen else "alternatives" if alts else None
    return action, {"message_type": mtype, "objective": objective, "tone": tone, "extra_context": extra}


def _generate(ctx: AppContext, prospect_id: int, action: str, data: dict) -> None:
    sv = ctx.services
    ok, brief = ui.run_action(ctx, lambda: validate_message_brief(data))
    if not ok:
        return
    if action == "generate":
        ok, result = ui.run_action(ctx, lambda: sv.messages.generate(ctx.engine, prospect_id, brief),
                                   spinner=ui.ai_spinner_text(ctx, "A preparar a mensagem"))
        if ok:
            ui.set_pending(TEXT_KEY, result.text)
            st.session_state[ORIGIN_KEY] = asdict(result.origin)
            st.session_state[BRIEF_KEY] = brief.model_dump(mode="json")
            st.session_state.pop(ALTS_KEY, None)
            st.rerun()
    else:
        ok, result = ui.run_action(ctx, lambda: sv.messages.alternatives(ctx.engine, prospect_id, brief),
                                   spinner=ui.ai_spinner_text(ctx, "A preparar três alternativas"))
        if ok:
            st.session_state[ALTS_KEY] = {"items": result.data.alternatives, "origin": asdict(result.origin)}
            st.session_state[BRIEF_KEY] = brief.model_dump(mode="json")
            st.rerun()


def _editor(ctx: AppContext, prospect_id: int) -> None:
    sv = ctx.services
    origin = st.session_state.get(ORIGIN_KEY)
    st.markdown("#### Mensagem")
    if origin:
        ui.origin_caption(origin)
    else:
        st.caption("Gera uma mensagem ou escreve-a diretamente.")
    text = st.text_area("Texto da mensagem", key=TEXT_KEY, height=280, max_chars=8000, label_visibility="collapsed")
    if not text.strip():
        return
    brief_data = st.session_state.get(BRIEF_KEY) or {}
    report = sv.messages.quality(prospect_id, text, char_limit=ctx.config.message_char_limit,
                                 extra_context=brief_data.get("extra_context", ""))
    ui.quality_box(report, char_limit=ctx.config.message_char_limit)
    if origin:
        ui.feedback_widget(ctx, origin.get("generation_id"), "message")

    with st.container(border=True):
        st.markdown("**Personalizar**")
        ops = list(MESSAGE_TRANSFORMS)
        c1, c2 = st.columns(2)
        operation = c1.selectbox("Ação", ops, format_func=lambda v: MESSAGE_TRANSFORMS[v], key="msg_op")
        instruction = c2.text_input("Instrução livre", key="msg_instruction", max_chars=500,
                                    disabled=operation != "custom",
                                    placeholder="Ex.: menciona apenas o serviço de automatização")
        if operation == "custom" and ctx.config.ai_mode == AIMode.DEMO:
            st.caption("As instruções livres exigem a IA local; no modo de demonstração não estão disponíveis.")
        if st.button("Aplicar", icon=":material/magic_button:", key="msg_apply"):
            ok, result = ui.run_action(ctx, lambda: sv.messages.transform(ctx.engine, prospect_id, text, operation,
                                                                          instruction),
                                       spinner=ui.ai_spinner_text(ctx, MESSAGE_TRANSFORMS[operation]))
            if ok:
                ui.set_pending(TEXT_KEY, result.text)
                st.session_state[ORIGIN_KEY] = asdict(result.origin)
                st.rerun()

    if st.button("Guardar como rascunho para aprovação", type="primary", icon=":material/save:"):
        data = brief_data or {"message_type": MessageType.INTRO, "objective": MESSAGE_OBJECTIVES[0], "tone": "Profissional"}
        ok, brief = ui.run_action(ctx, lambda: validate_message_brief(data))
        if ok:
            provider = origin["provider"] if origin else "manual"
            ok, _ = ui.run_action(ctx, lambda: sv.messages.save_draft(
                prospect_id, text, brief, provider=provider, model=origin["model"] if origin else "",
                prompt_version=origin["prompt_version"] if origin else ""))
            if ok:
                for key in (ORIGIN_KEY, BRIEF_KEY, ALTS_KEY):
                    st.session_state.pop(key, None)
                ui.set_pending(TEXT_KEY, "")  # o widget já foi criado nesta execução
                ui.flash("Rascunho guardado. Revê-o e aprova-o na lista abaixo antes de o usar.")
                st.rerun()


def _alternatives() -> None:
    alts = st.session_state.get(ALTS_KEY)
    if not alts:
        return
    st.markdown("#### Alternativas")
    ui.origin_caption(alts["origin"])
    tabs = st.tabs([f"Versão {i + 1}" for i in range(len(alts["items"]))])
    for i, (tab, text) in enumerate(zip(tabs, alts["items"], strict=False)):
        with tab:
            st.text(text)
            if st.button("Usar esta versão", key=f"msg_use_alt_{i}", icon=":material/check:"):
                ui.set_pending(TEXT_KEY, text)
                st.session_state[ORIGIN_KEY] = alts["origin"]
                st.rerun()


@st.dialog("Aprovar mensagem")
def _approve_dialog(ctx: AppContext, message: CommercialMessage) -> None:
    st.text(message.content)
    confirmed = st.checkbox(APPROVAL_STATEMENT, key=f"msg_confirm_{message.id}")
    st.caption("A aprovação humana é obrigatória antes de qualquer utilização externa da mensagem.")
    c1, c2 = st.columns(2)
    if c1.button("Aprovar", type="primary", disabled=not confirmed):
        ok, _ = ui.run_action(ctx, lambda: ctx.services.messages.approve(message.id, confirmed=confirmed))
        if ok:
            ui.flash("Mensagem aprovada. Já a podes copiar e enviar manualmente.")
            st.rerun()
    if c2.button("Cancelar"):
        st.rerun()


@st.dialog("Registar envio manual")
def _sent_dialog(ctx: AppContext, message: CommercialMessage) -> None:
    st.write("Regista que enviaste esta mensagem fora da aplicação (por exemplo, no LinkedIn). A aplicação não envia nada.")
    sent_on = st.date_input("Data de envio", value=today_local(), max_value=today_local(), format="DD/MM/YYYY")
    update_stage = st.checkbox("Atualizar o CRM (criar oportunidade ou passar a «Contactado», se ainda não estiver)",
                               value=True)
    c1, c2 = st.columns(2)
    if c1.button("Registar envio", type="primary"):
        ok, result = ui.run_action(ctx, lambda: ctx.services.messages.mark_sent(message.id, sent_on=sent_on,
                                                                                update_stage=update_stage))
        if ok:
            extra = ""
            if result.opportunity_created:
                extra = " Foi criada uma oportunidade no CRM na fase «Contactado»."
            elif result.stage_changed:
                extra = " A oportunidade passou para «Contactado»."
            ui.flash("Envio registado e interação adicionada ao histórico do CRM." + extra)
            st.rerun()
    if c2.button("Cancelar"):
        st.rerun()


def _saved_messages(ctx: AppContext, prospect_id: int) -> None:
    sv = ctx.services
    messages = sv.messages.list(prospect_id=prospect_id)
    st.markdown("#### Mensagens guardadas para esta empresa")
    if not messages:
        st.caption("Ainda não há mensagens guardadas para este potencial cliente.")
        return
    for msg in messages:
        title = f"{MESSAGE_TYPE_LABELS.get(msg.message_type, msg.message_type)} · {format_datetime(msg.created_at)}"
        with st.expander(title, expanded=msg.status == MessageStatus.DRAFT):
            ui.badge(MESSAGE_STATUS_LABELS[msg.status], MESSAGE_STATUS_COLORS[msg.status])
            ui.stored_origin_caption(msg.provider, msg.model)
            if msg.status == MessageStatus.DRAFT:
                edited = st.text_area("Texto", value=msg.content, key=f"msg_edit_{msg.id}", height=200, max_chars=8000)
                row = st.container(horizontal=True)
                if row.button("Guardar alterações", key=f"msg_save_{msg.id}", disabled=edited == msg.content):
                    ok, _ = ui.run_action(ctx, lambda m=msg, e=edited: sv.messages.update_content(m.id, e))
                    if ok:
                        ui.flash("Alterações guardadas.")
                        st.rerun()
                if row.button("Aprovar", key=f"msg_approve_{msg.id}", type="primary", icon=":material/verified:",
                             disabled=edited != msg.content, help="Guarda primeiro as alterações."):
                    _approve_dialog(ctx, msg)
                if row.button("Descartar", key=f"msg_discard_{msg.id}", icon=":material/block:"):
                    ok, _ = ui.run_action(ctx, lambda m=msg: sv.messages.discard(m.id))
                    if ok:
                        st.rerun()
            elif msg.status == MessageStatus.APPROVED:
                st.caption(f"Aprovada em {format_datetime(msg.approved_at)}. Copia o texto e envia-o manualmente.")
                st.code(msg.content, language=None, wrap_lines=True)
                row = st.container(horizontal=True)
                if row.button("Registar envio manual", key=f"msg_sent_{msg.id}", type="primary", icon=":material/send:"):
                    _sent_dialog(ctx, msg)
                with row.popover("Voltar a editar", icon=":material/edit:"):
                    st.caption("Editar uma mensagem aprovada devolve-a a rascunho e exige nova aprovação.")
                    edited = st.text_area("Texto", value=msg.content, key=f"msg_reedit_{msg.id}", height=200)
                    if st.button("Guardar como rascunho", key=f"msg_reedit_save_{msg.id}"):
                        ok, _ = ui.run_action(ctx, lambda m=msg, e=edited: sv.messages.update_content(m.id, e))
                        if ok:
                            st.rerun()
                if row.button("Descartar", key=f"msg_discard_{msg.id}", icon=":material/block:"):
                    ok, _ = ui.run_action(ctx, lambda m=msg: sv.messages.discard(m.id))
                    if ok:
                        st.rerun()
            elif msg.status == MessageStatus.SENT:
                st.caption(f"Enviada manualmente a {format_date(msg.sent_on)}.")
                st.code(msg.content, language=None, wrap_lines=True)
            else:
                st.text(msg.content)
                if st.button("Eliminar", key=f"msg_delete_{msg.id}", icon=":material/delete:"):
                    ok, _ = ui.run_action(ctx, lambda m=msg: sv.messages.delete(m.id))
                    if ok:
                        st.rerun()


def render() -> None:
    ctx = require_context()
    ui.page_header("Mensagens comerciais", "Prepara abordagens personalizadas com base no perfil, nos dados do potencial "
                                           "cliente e no histórico do CRM.")
    ui.require_profile(ctx)
    st.info("Nada é enviado pela aplicação. Cada mensagem tem de ser aprovada por ti antes de ser copiada e enviada "
            "manualmente.", icon=":material/verified_user:")
    prospect_id = _prospect_selector(ctx)
    if prospect_id is None:
        return
    has_history = _context_card(ctx, prospect_id)
    left, right = st.columns([2, 3], gap="large")
    with left:
        st.markdown("#### Pedido")
        action, data = _brief_form(ctx, has_history)
        if action:
            _generate(ctx, prospect_id, action, data)
    with right:
        _editor(ctx, prospect_id)
        _alternatives()
    st.divider()
    _saved_messages(ctx, prospect_id)
    navigation.link("crm", "Ver no CRM", ":material/view_kanban:")
