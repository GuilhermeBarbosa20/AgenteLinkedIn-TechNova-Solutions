"""Página: Agente IA — conversa sobre o que publicar e propostas com gráfico, carrossel ou sondagem."""

from __future__ import annotations

from dataclasses import asdict

import streamlit as st

from growth_agent.constants import AIMode, PostStatus, PostType
from growth_agent.ui import components as ui
from growth_agent.ui import navigation
from growth_agent.ui import publish as publish_ui
from growth_agent.ui.context import AppContext, require_context

HISTORY_KEY = "agent_history"
SUGGESTIONS = [
    "Quero uma publicação sobre um tema da minha área. Ajuda-me a escolher.",
    "O que funcionou melhor nas minhas publicações e o que devo publicar esta semana?",
    "Faz-me uma sondagem para conhecer melhor o meu público.",
    "Quero um carrossel com um guia passo a passo.",
]


def _pick_suggestion() -> None:
    picked = st.session_state.get("agent_suggestion")
    if picked:
        st.session_state["_agent_pending"] = picked
        st.session_state["agent_suggestion"] = None


def _clear() -> None:
    for key in list(st.session_state):
        if str(key).startswith(("agent_p", "agent_history")):
            del st.session_state[key]


def _mode_note(ctx: AppContext) -> None:
    mode = ctx.config.ai_mode
    if mode == AIMode.CLAUDE:
        st.caption(f":material/psychology: A pensar com o Claude ({ctx.config.claude_model}). Cada mensagem é "
                   "enviada à Anthropic e é paga na tua conta.")
    elif mode == AIMode.LOCAL:
        st.caption(f":material/memory: A pensar com a IA local ({ctx.config.ollama_model}), neste computador. "
                   "Para respostas mais elaboradas, podes escolher o Claude nas Definições.")
    else:
        st.caption(":material/smart_toy: Modo de demonstração: as respostas são predefinidas (sem IA). Escolhe o "
                   "Claude ou a IA local nas Definições para conversar a sério.")


def _save_to_calendar(ctx: AppContext, text: str, title: str, selection: publish_ui.MediaSelection,
                      origin: dict | None) -> None:
    def create():  # noqa: ANN202
        post = ctx.services.content.create(
            {"title": title, "content": text, "post_type": PostType.EDUCATIONAL, "objective": "", "pillar": ""},
            status=PostStatus.IN_REVIEW, origin_provider=(origin or {}).get("provider", "manual"),
            origin_model=(origin or {}).get("model", ""), prompt_version=(origin or {}).get("prompt_version", ""))
        publish_ui.save_media(ctx, post.id, selection)
        return post

    ok, post = ui.run_action(ctx, create)
    if ok:
        ui.flash(f"«{post.title}» foi guardada no calendário com o estado «Em revisão».")
        st.rerun()


def _proposal_editor(ctx: AppContext, index: int, proposal: dict, origin: dict | None) -> None:
    key = f"agent_p{index}"
    if not st.session_state.get(f"{key}_seeded"):
        st.session_state[f"{key}_text"] = proposal.get("text", "")
        st.session_state[f"{key}_title"] = proposal.get("title", "")
        publish_ui.seed_from_proposal(f"{key}_media", proposal)
        st.session_state[f"{key}_seeded"] = True
    with st.container(border=True):
        st.markdown("**Proposta do agente** — revê e ajusta antes de guardar ou publicar")
        title = st.text_input("Título interno", key=f"{key}_title", max_chars=150)
        text = st.text_area("Texto da publicação", key=f"{key}_text", height=230, max_chars=3000)
        if text.strip():
            report = ctx.services.content.quality(text, None, char_limit=ctx.config.post_char_limit,
                                                  max_hashtags=ctx.config.max_hashtags)
            ui.quality_box(report, char_limit=ctx.config.post_char_limit)
        selection = publish_ui.media_picker(ctx, f"{key}_media", text=text)
        row = st.container(horizontal=True)
        if row.button("Guardar no calendário", icon=":material/event:", key=f"{key}_save",
                      disabled=not text.strip() or bool(selection.problem)):
            _save_to_calendar(ctx, text, title or text.splitlines()[0][:150], selection, origin)
        if row.button("Abrir no criador de conteúdos", icon=":material/edit_note:", key=f"{key}_open",
                      disabled=not text.strip()):
            ui.set_pending("cc_text", text)
            st.session_state["cc_origin"] = origin
            st.session_state.pop("cc_brief", None)
            navigation.go("conteudos")
        publish_ui.publish_controls(ctx, key, text=text, title=title, selection=selection, origin=origin)


def _history(ctx: AppContext) -> None:
    history = st.session_state.get(HISTORY_KEY, [])
    last_proposal = max((i for i, h in enumerate(history) if h.get("proposal")), default=None)
    for index, item in enumerate(history):
        with st.chat_message(item["role"], avatar=":material/person:" if item["role"] == "user"
                             else ":material/smart_toy:"):
            ui.safe_markdown(item["content"])
            if item["role"] == "assistant":
                ui.origin_caption(item.get("origin"))
                proposal = item.get("proposal")
                if proposal and index == last_proposal:
                    _proposal_editor(ctx, index, proposal, item.get("origin"))
                elif proposal:
                    with st.expander(f"Proposta anterior: {proposal.get('title', '')}", icon=":material/history:"):
                        st.text(proposal.get("text", ""))


def _send(ctx: AppContext, message: str) -> None:
    history = st.session_state.setdefault(HISTORY_KEY, [])
    previous = [{"role": h["role"], "content": h["content"]} for h in history]
    history.append({"role": "user", "content": message})
    ok, result = ui.run_action(ctx, lambda: ctx.services.agent.turn(ctx.engine, message, previous),
                               spinner=ui.ai_spinner_text(ctx, "O agente está a pensar"))
    if not ok:
        history.pop()
        return
    proposal = result.data.proposal.model_dump() if result.data.proposal else None
    history.append({"role": "assistant", "content": result.data.reply, "proposal": proposal,
                    "origin": asdict(result.origin)})
    st.rerun()


def render() -> None:
    ctx = require_context()
    ui.page_header("Agente IA", "Conversa sobre o que queres publicar. O agente usa o teu perfil, a estratégia, o "
                                "calendário e as estatísticas do teu LinkedIn, e propõe publicações com gráfico, "
                                "carrossel ou sondagem.")
    ui.require_profile(ctx)
    _mode_note(ctx)
    top = st.container(horizontal=True)
    if st.session_state.get(HISTORY_KEY) and top.button("Nova conversa", icon=":material/add_comment:"):
        _clear()
        st.rerun()
    if not st.session_state.get(HISTORY_KEY):
        st.pills("Sugestões para começar", SUGGESTIONS, key="agent_suggestion", on_change=_pick_suggestion)
        if not ctx.services.linkedin.analysis_context():
            st.caption(":material/info: O agente ainda não tem estatísticas do teu LinkedIn. Importa-as em Análise "
                       "LinkedIn → Importar dados para ele saber o que funciona melhor contigo.")
    _history(ctx)
    pending = st.session_state.pop("_agent_pending", None)
    message = st.chat_input("Escreve ao agente…", max_chars=2000)
    if pending or message:
        _send(ctx, (message or pending or "").strip())
    st.caption("A conversa fica só nesta sessão. Nada é guardado nem publicado sem carregares no botão respetivo.")
