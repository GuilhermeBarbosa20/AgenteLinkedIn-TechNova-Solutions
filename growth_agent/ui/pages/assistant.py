"""Página: Assistente central de IA."""

from __future__ import annotations

import streamlit as st

from growth_agent.services.assistant_service import SUGGESTED_QUESTIONS, consistency_warnings
from growth_agent.ui import components as ui
from growth_agent.ui.context import AppContext, require_context
from growth_agent.utils.dates import format_datetime

CONVO_KEY = "asst_conversation"
PENDING_KEY = "asst_pending_question"


def _suggested() -> None:
    picked = st.session_state.get("asst_suggested")
    if picked:
        st.session_state[PENDING_KEY] = picked
        st.session_state["asst_suggested"] = None


def _conversation_bar(ctx: AppContext) -> int:
    sv = ctx.services.assistant
    conversations = sv.conversations()
    if not conversations:
        convo = sv.new_conversation()
        conversations = [convo]
    ids = [c.id for c in conversations]
    if st.session_state.get(CONVO_KEY) not in ids:
        st.session_state[CONVO_KEY] = ids[0]
    labels = {c.id: f"{c.title} · {format_datetime(c.created_at)}" for c in conversations}
    c1, c2, c3 = st.columns([5, 2, 2], vertical_alignment="bottom")
    current = c1.selectbox("Conversa", ids, format_func=lambda i: labels[i], key=CONVO_KEY)
    if c2.button("Nova conversa", icon=":material/add_comment:", width="stretch"):
        convo = sv.new_conversation()
        st.session_state["_asst_new"] = convo.id  # aplicado antes de o seletor ser criado na próxima execução
        st.rerun()
    if c3.button("Eliminar conversa", icon=":material/delete:", width="stretch"):
        ok, _ = ui.run_action(ctx, lambda: sv.delete_conversation(current))
        if ok:
            st.rerun()
    return current


def render() -> None:
    ctx = require_context()
    ui.page_header("Assistente IA", "Perguntas sobre a tua estratégia, conteúdos, potenciais clientes e oportunidades.")
    ui.require_profile(ctx)
    st.info("O assistente usa apenas os dados guardados nesta aplicação. Não consulta o LinkedIn nem a Internet, e "
            "não cria, altera nem elimina registos.", icon=":material/lock:")
    new_id = st.session_state.pop("_asst_new", None)
    if new_id is not None:
        st.session_state[CONVO_KEY] = new_id
    conversation_id = _conversation_bar(ctx)

    st.pills("Perguntas sugeridas", SUGGESTED_QUESTIONS, key="asst_suggested", on_change=_suggested)

    messages = ctx.services.assistant.messages_of(conversation_id)
    last_assistant = max((m.id for m in messages if m.role == "assistant"), default=None)
    for message in messages:
        with st.chat_message("user" if message.role == "user" else "assistant"):
            if message.role == "user":
                st.text(message.content)
                continue
            for warning in consistency_warnings(message.content, message.sources or []):
                st.warning(warning, icon=":material/report:")
            ui.safe_markdown(message.content)
            if message.provider == "demo":
                st.caption(":material/science: Resposta predefinida (modo de demonstração)")
            else:
                st.caption(f":material/memory: IA local ({message.model}) — confirma nos dados exatos abaixo")
            if message.sources:
                with st.expander("Dados exatos usados nesta resposta (calculados pela aplicação)",
                                 icon=":material/dataset:", expanded=message.id == last_assistant):
                    for source in message.sources:
                        if isinstance(source, dict):
                            if source.get("primary", True):
                                st.markdown(f"**{source['label']}**")
                                st.text(source["text"])
                        else:  # conversas antigas guardavam apenas o nome da fonte
                            st.markdown(f"- {source}")

    typed = st.chat_input("Escreve uma pergunta…", max_chars=1500)
    question = typed or st.session_state.pop(PENDING_KEY, None)
    if question:
        with st.chat_message("user"):
            st.text(question)
        with st.chat_message("assistant"):
            ok, _ = ui.run_action(ctx, lambda: ctx.services.assistant.ask(ctx.engine, conversation_id, question),
                                  spinner=ui.ai_spinner_text(ctx, "A analisar os dados"))
        if ok:
            st.rerun()
