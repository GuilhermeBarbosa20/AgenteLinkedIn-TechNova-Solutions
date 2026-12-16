"""Página: Criador de conteúdos LinkedIn."""

from __future__ import annotations

from dataclasses import asdict
from datetime import timedelta

import streamlit as st

from growth_agent.constants import (
    CONTENT_TRANSFORMS,
    POST_LENGTH_LABELS,
    POST_OBJECTIVES,
    POST_TYPE_LABELS,
    TONES,
    PostLength,
    PostStatus,
    PostType,
)
from growth_agent.schemas.inputs import ContentBrief
from growth_agent.services.content_service import validate_brief
from growth_agent.ui import components as ui
from growth_agent.ui import navigation
from growth_agent.ui import publish as publish_ui
from growth_agent.ui.context import AppContext, require_context
from growth_agent.utils.dates import today_local

TEXT_KEY = "cc_text"
ORIGIN_KEY = "cc_origin"
BRIEF_KEY = "cc_brief"
ALTS_KEY = "cc_alternatives"
TAGS_KEY = "cc_hashtags"


def _pick_theme() -> None:
    picked = st.session_state.get("cc_theme_pick")
    if picked:
        st.session_state["cc_topic"] = picked


def _brief_form(ctx: AppContext) -> tuple[str | None, dict]:
    sv = ctx.services
    profile = sv.profile.require()
    pillars = sv.strategy.pillars()
    themes = sv.strategy.themes()
    if themes:
        st.pills("Temas sugeridos pela estratégia ativa", themes, key="cc_theme_pick", on_change=_pick_theme,
                 help="Clica num tema para o usar no pedido.")
    else:
        st.caption("Gera uma estratégia para receberes sugestões de temas e pilares editoriais.")
    with st.form("cc_brief_form", border=True):
        topic = st.text_input("Tema *", key="cc_topic", max_chars=200,
                              placeholder="Ex.: como saber se um processo deve ser automatizado")
        pillar = st.selectbox("Pilar editorial", ["(sem pilar)", *pillars], key="cc_pillar")
        c1, c2 = st.columns(2)
        objective = c1.selectbox("Objetivo *", POST_OBJECTIVES, key="cc_objective")
        post_type = c2.selectbox("Tipo de publicação", list(PostType), format_func=lambda v: POST_TYPE_LABELS[v],
                                 key="cc_type")
        c1, c2 = st.columns(2)
        tone_default = TONES.index(profile.tone) if profile.tone in TONES else 0
        tone = c1.selectbox("Tom de voz", TONES, index=tone_default, key="cc_tone")
        length = c2.selectbox("Comprimento", list(PostLength), index=1, format_func=lambda v: POST_LENGTH_LABELS[v],
                              key="cc_length")
        audience = st.text_input("Público-alvo", value=profile.target_audience, key="cc_audience", max_chars=400)
        cta = st.text_input("Chamada para ação", key="cc_cta", max_chars=200,
                            placeholder="Ex.: Envie-nos mensagem para uma conversa de 20 minutos")
        keywords = st.text_input("Palavras-chave", key="cc_keywords", max_chars=300, placeholder="Separadas por vírgulas")
        extra = st.text_area("Informações adicionais", key="cc_extra", max_chars=2000,
                             help="Factos que a IA pode usar (ex.: detalhes de uma novidade). A IA não deve inventar outros.")
        generate = st.form_submit_button("Gerar publicação", type="primary", icon=":material/auto_awesome:",
                                         width="stretch")
        alternatives = st.form_submit_button("Gerar 3 alternativas", icon=":material/dynamic_feed:", width="stretch")
    action = "generate" if generate else "alternatives" if alternatives else None
    data = {"topic": topic, "objective": objective, "audience": audience, "tone": tone, "length": length,
            "post_type": post_type, "cta": cta, "keywords": keywords, "extra": extra,
            "pillar": "" if pillar == "(sem pilar)" else pillar}
    return action, data


def _handle_generation(ctx: AppContext, action: str, data: dict) -> None:
    sv = ctx.services
    ok, brief = ui.run_action(ctx, lambda: validate_brief(data))
    if not ok:
        return
    if action == "generate":
        ok, result = ui.run_action(ctx, lambda: sv.content.generate(ctx.engine, brief),
                                   spinner=ui.ai_spinner_text(ctx, "A escrever a publicação"))
        if ok:
            ui.set_pending(TEXT_KEY, result.text)
            st.session_state[ORIGIN_KEY] = asdict(result.origin)
            st.session_state[BRIEF_KEY] = brief.model_dump(mode="json")
            st.session_state.pop(ALTS_KEY, None)
            st.session_state.pop(TAGS_KEY, None)
            st.rerun()
    else:
        ok, result = ui.run_action(ctx, lambda: sv.content.alternatives(ctx.engine, brief),
                                   spinner=ui.ai_spinner_text(ctx, "A escrever três alternativas"))
        if ok:
            st.session_state[ALTS_KEY] = {"items": result.data.alternatives, "origin": asdict(result.origin)}
            st.session_state[BRIEF_KEY] = brief.model_dump(mode="json")
            st.rerun()


def _result_panel(ctx: AppContext) -> None:
    sv = ctx.services
    cfg = ctx.config
    origin = st.session_state.get(ORIGIN_KEY)
    brief_data = st.session_state.get(BRIEF_KEY)
    brief = ContentBrief(**brief_data) if brief_data else None

    st.markdown("#### Publicação")
    if origin:
        ui.origin_caption(origin)
    else:
        st.caption("Gera uma publicação com o pedido à esquerda ou escreve diretamente no campo abaixo.")
    text = st.text_area("Texto da publicação (editável)", key=TEXT_KEY, height=340, max_chars=10000,
                        label_visibility="collapsed", placeholder="O texto gerado aparece aqui e pode ser editado.")
    if not text.strip():
        return
    report = sv.content.quality(text, brief, char_limit=cfg.post_char_limit, max_hashtags=cfg.max_hashtags)
    ui.quality_box(report, char_limit=cfg.post_char_limit)
    if origin:
        ui.feedback_widget(ctx, origin.get("generation_id"), "content")

    with st.container(border=True):
        st.markdown("**Melhorar o texto**")
        c1, c2 = st.columns(2)
        operation = c1.selectbox("Ação", list(CONTENT_TRANSFORMS), format_func=lambda v: CONTENT_TRANSFORMS[v],
                                 key="cc_op")
        tone = c2.selectbox("Novo tom", TONES, key="cc_new_tone", disabled=operation != "tone")
        if st.button("Aplicar", icon=":material/magic_button:"):
            ok, result = ui.run_action(ctx, lambda: sv.content.transform(ctx.engine, text, operation, tone=tone),
                                       spinner=ui.ai_spinner_text(ctx, CONTENT_TRANSFORMS[operation]))
            if ok:
                ui.set_pending(TEXT_KEY, result.text)
                st.session_state[ORIGIN_KEY] = asdict(result.origin)
                st.rerun()

        if st.button("Sugerir hashtags", icon=":material/tag:"):
            keywords = brief.keywords if brief else ""
            ok, result = ui.run_action(
                ctx, lambda: sv.content.hashtags(ctx.engine, text, keywords, max(1, cfg.max_hashtags)),
                spinner=ui.ai_spinner_text(ctx, "A sugerir hashtags"))
            if ok:
                st.session_state[TAGS_KEY] = result.data.hashtags[: max(1, cfg.max_hashtags)]
        tags = st.session_state.get(TAGS_KEY)
        if tags:
            st.write(" ".join(tags))
            if st.button("Acrescentar hashtags ao texto", icon=":material/add:"):
                ui.set_pending(TEXT_KEY, text.rstrip() + "\n\n" + " ".join(tags))
                st.session_state.pop(TAGS_KEY, None)
                st.rerun()

    default_title = (brief.topic if brief else text.splitlines()[0])[:150]
    with st.container(border=True):
        st.markdown("**Média e publicação**")
        selection = publish_ui.media_picker(ctx, "cc_media", text=text)
        publish_ui.publish_controls(
            ctx, "cc", text=text, title=st.session_state.get("cc_title") or default_title, selection=selection,
            post_type=brief.post_type if brief else PostType.EDUCATIONAL, objective=brief.objective if brief else "",
            pillar=brief.pillar if brief else "", origin=origin)

    with st.expander("Copiar texto para publicar manualmente no LinkedIn", icon=":material/content_copy:"):
        st.caption("Usa o botão de cópia no canto do bloco. A aplicação não publica nada automaticamente.")
        st.code(text, language=None, wrap_lines=True)

    with st.container(border=True):
        st.markdown("**Guardar**")
        st.caption("A média escolhida acima é guardada com a publicação.")
        title = st.text_input("Título interno *", value=default_title, key="cc_title", max_chars=150)
        planned = st.date_input("Data planeada (para enviar para o calendário)",
                                value=today_local() + timedelta(days=3), min_value=today_local(),
                                format="DD/MM/YYYY", key="cc_date")
        row = st.container(horizontal=True)
        post_data = {
            "title": title, "content": text,
            "post_type": brief.post_type if brief else PostType.EDUCATIONAL,
            "objective": brief.objective if brief else "", "pillar": brief.pillar if brief else "",
        }
        provider = origin["provider"] if origin else "manual"
        model = origin["model"] if origin else ""
        version = origin["prompt_version"] if origin else ""
        def create_with_media(status: PostStatus, planned_date=None):  # noqa: ANN001, ANN202
            post = sv.content.create(post_data, status=status, planned_date=planned_date, origin_provider=provider,
                                     origin_model=model, prompt_version=version)
            publish_ui.save_media(ctx, post.id, selection)
            return post

        if row.button("Guardar como rascunho", icon=":material/draft:"):
            ok, post = ui.run_action(ctx, lambda: create_with_media(PostStatus.DRAFT))
            if ok:
                ui.flash(f"Rascunho «{post.title}» guardado no calendário editorial (sem data).")
                st.rerun()
        if row.button("Enviar para o calendário", type="primary", icon=":material/event:"):
            ok, post = ui.run_action(ctx, lambda: create_with_media(PostStatus.IN_REVIEW, planned))
            if ok:
                ui.flash(f"«{post.title}» foi enviada para o calendário com o estado «Em revisão». "
                         "Aprova-a no calendário antes de a planear.")
                st.rerun()
        navigation.link("calendario", "Abrir calendário editorial", ":material/calendar_month:")


def _alternatives_panel() -> None:
    alts = st.session_state.get(ALTS_KEY)
    if not alts:
        return
    st.markdown("#### Alternativas")
    ui.origin_caption(alts["origin"])
    tabs = st.tabs([f"Versão {i + 1}" for i in range(len(alts["items"]))])
    for i, (tab, text) in enumerate(zip(tabs, alts["items"], strict=False)):
        with tab:
            st.text(text)
            if st.button("Usar esta versão", key=f"cc_use_alt_{i}", icon=":material/check:"):
                ui.set_pending(TEXT_KEY, text)
                st.session_state[ORIGIN_KEY] = alts["origin"]
                st.rerun()


def render() -> None:
    ctx = require_context()
    ui.page_header("Criador de conteúdos", "Publicações para o LinkedIn alinhadas com o perfil e a estratégia. "
                                           "Revê sempre o texto antes de o usar.")
    ui.require_profile(ctx)
    left, right = st.columns([2, 3], gap="large")
    with left:
        st.markdown("#### Pedido")
        action, data = _brief_form(ctx)
        if action:
            _handle_generation(ctx, action, data)
    with right:
        _result_panel(ctx)
        _alternatives_panel()
