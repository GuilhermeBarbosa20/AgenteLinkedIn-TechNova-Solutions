"""Componentes de média e publicação no LinkedIn, reutilizados no criador, no calendário, no plano e no agente.

Nada é publicado sem o utilizador carregar em «Publicar no LinkedIn», rever o texto e a média e confirmar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import streamlit as st

from growth_agent.constants import PostType
from growth_agent.linkedin.publisher import (
    MAX_VIDEO_BYTES,
    MEDIA_KINDS,
    VISIBILITIES,
    PublishMedia,
    validate_media,
)
from growth_agent.media.cards import TEMPLATES, THEMES
from growth_agent.schemas.ai_outputs import POLL_DURATIONS, CardContent, CarouselContent, PollDraft
from growth_agent.services.errors import DomainError
from growth_agent.services.publishing_service import PublishRequest
from growth_agent.ui import components as ui
from growth_agent.ui import navigation
from growth_agent.ui.context import AppContext

CHOICES = {
    "none": "Só texto",
    "card": "Gráfico (imagem)",
    "carousel": "Carrossel (PDF)",
    "image": "A minha imagem",
    "video": "O meu vídeo",
    "poll": "Sondagem",
}
CHOICE_HELP = {
    "card": "A aplicação desenha uma imagem 1080×1080 com o texto que escolheres (citação, dicas, frase ou número).",
    "carousel": "Diapositivos num PDF; o LinkedIn mostra-os como carrossel. Usa a API de documentos do LinkedIn, "
                "que pode exigir aprovação para a tua aplicação.",
    "image": "Carrega uma fotografia ou imagem tua (PNG, JPG ou GIF).",
    "video": "Carrega um vídeo teu em MP4 (até 200 MB). A aplicação não cria vídeos.",
    "poll": "Pergunta ao teu público com 2 a 4 opções. Usa a API de sondagens do LinkedIn, que pode exigir "
            "aprovação para a tua aplicação.",
}


@dataclass
class MediaSelection:
    media: PublishMedia | None = None
    meta: dict = field(default_factory=dict)
    problem: str = ""

    @property
    def kind(self) -> str:
        return self.media.kind if self.media is not None else "none"


def _footer_default(ctx: AppContext) -> str:
    return ctx.user.display_name[:60]


def seed_from_proposal(key: str, proposal: dict) -> None:
    """Pré-preenche o seletor de média com a proposta do agente (antes de os widgets existirem)."""
    media = proposal.get("media") or "none"
    if media in CHOICES:
        st.session_state.setdefault(f"{key}_choice", media)
    if proposal.get("card"):
        _set_card(key, proposal["card"], pending=False)
    if proposal.get("carousel"):
        st.session_state.setdefault(f"{key}_slides", proposal["carousel"]["slides"])
    if proposal.get("poll"):
        _set_poll(key, proposal["poll"], pending=False)


def _set(key: str, value: Any, *, pending: bool) -> None:
    if pending:
        ui.set_pending(key, value)
    else:
        st.session_state.setdefault(key, value)


def _set_card(key: str, card: dict, *, pending: bool = True) -> None:
    _set(f"{key}_c_template", card.get("template", "statement"), pending=pending)
    _set(f"{key}_c_title", card.get("title", ""), pending=pending)
    _set(f"{key}_c_lines", "\n".join(card.get("lines") or []), pending=pending)
    _set(f"{key}_c_highlight", card.get("highlight", ""), pending=pending)
    st.session_state[f"{key}_card_ready"] = True


def _set_poll(key: str, poll: dict, *, pending: bool = True) -> None:
    _set(f"{key}_p_question", poll.get("question", ""), pending=pending)
    options = list(poll.get("options") or []) + ["", "", "", ""]
    for i in range(4):
        _set(f"{key}_p_opt{i}", options[i], pending=pending)
    _set(f"{key}_p_duration", poll.get("duration", "SEVEN_DAYS"), pending=pending)
    st.session_state[f"{key}_poll_ready"] = True


def _card_editor(ctx: AppContext, key: str, text: str) -> MediaSelection:
    sv = ctx.services
    c1, c2 = st.columns(2)
    if c1.button("Gerar texto do gráfico com a IA", key=f"{key}_c_gen", icon=":material/auto_awesome:"):
        ok, result = ui.run_action(ctx, lambda: sv.media.card_text(ctx.engine, text),
                                   spinner=ui.ai_spinner_text(ctx, "A preparar o gráfico"))
        if ok:
            _set_card(key, result.data.model_dump())
            st.rerun()
    if c2.button("Escrever eu", key=f"{key}_c_blank", icon=":material/edit:"):
        first = next((line for line in text.splitlines() if line.strip()), "A minha ideia")
        _set_card(key, {"template": "statement", "title": first[:120], "lines": []})
        st.rerun()
    if not st.session_state.get(f"{key}_card_ready"):
        st.caption("Gera o texto do gráfico com a IA ou escreve-o tu.")
        return MediaSelection(problem="Prepara primeiro o gráfico.")
    left, right = st.columns([3, 2])
    with left:
        template = st.selectbox("Modelo", list(TEMPLATES), format_func=TEMPLATES.get, key=f"{key}_c_template")
        title = st.text_area("Texto principal", key=f"{key}_c_title", max_chars=160, height=90)
        lines = st.text_area("Linhas (uma por linha)", key=f"{key}_c_lines", height=110,
                             help="Dicas, subtítulo ou autor, conforme o modelo.")
        highlight = st.text_input("Número em destaque", key=f"{key}_c_highlight", max_chars=12,
                                  disabled=template != "number",
                                  help="Só para o modelo «Número-chave». Usa apenas números verdadeiros.")
        c1, c2 = st.columns(2)
        theme = c1.selectbox("Cores", list(THEMES), format_func=lambda t: THEMES[t].label, key=f"{key}_c_theme")
        footer = c2.text_input("Rodapé", value=_footer_default(ctx), key=f"{key}_c_footer", max_chars=60)
    try:
        card = CardContent(template=template, title=title, lines=lines.splitlines(), highlight=highlight)
    except ValueError:
        with right:
            st.warning("Escreve o texto principal do gráfico (pelo menos 3 caracteres).")
        return MediaSelection(problem="O gráfico ainda não tem texto.")
    card = sv.media.safe_card(card, text + "\n" + highlight if template == "number" else text)
    if template == "number" and card.template != "number":
        with right:
            st.warning("O número em destaque não aparece no texto da publicação: o gráfico usa o modelo «Frase "
                       "de destaque» para não apresentar números sem origem.")
    png = sv.media.render_card(card, theme=theme, footer=footer)
    with right:
        st.image(png, caption="Pré-visualização (1080×1080)", width="stretch")
    return MediaSelection(PublishMedia("image", png, "grafico.png", card.title[:100]),
                          {"card": card.model_dump(), "theme": theme, "footer": footer})


def _carousel_editor(ctx: AppContext, key: str, text: str) -> MediaSelection:
    sv = ctx.services
    c1, c2 = st.columns([1, 2], vertical_alignment="bottom")
    count = c1.number_input("Diapositivos", 3, 8, 5, key=f"{key}_s_count")
    if c2.button("Gerar diapositivos com a IA", key=f"{key}_s_gen", icon=":material/auto_awesome:"):
        ok, result = ui.run_action(ctx, lambda: sv.media.carousel_text(ctx.engine, text, slides=int(count)),
                                   spinner=ui.ai_spinner_text(ctx, "A preparar os diapositivos"))
        if ok:
            st.session_state[f"{key}_slides"] = [s.model_dump() for s in result.data.slides]
            st.session_state.pop(f"{key}_s_editor", None)
            st.rerun()
    slides = st.session_state.get(f"{key}_slides")
    if not slides:
        st.caption("Gera os diapositivos com a IA; depois podes editar o texto de cada um.")
        return MediaSelection(problem="Prepara primeiro os diapositivos.")
    edited = st.data_editor(slides, key=f"{key}_s_editor", num_rows="dynamic", width="stretch",
                            column_config={"title": st.column_config.TextColumn("Título", max_chars=100, required=True),
                                           "body": st.column_config.TextColumn("Texto", max_chars=420)})
    c1, c2 = st.columns(2)
    theme = c1.selectbox("Cores", list(THEMES), format_func=lambda t: THEMES[t].label, key=f"{key}_s_theme")
    footer = c2.text_input("Rodapé", value=_footer_default(ctx), key=f"{key}_s_footer", max_chars=60)
    title = st.text_input("Título do documento no LinkedIn", key=f"{key}_s_doc_title", max_chars=120,
                          value=(edited[0]["title"] if edited and edited[0].get("title") else "Carrossel"))
    try:
        carousel = CarouselContent(slides=[{"title": s.get("title") or "", "body": s.get("body") or ""}
                                           for s in edited if (s.get("title") or "").strip()])
    except ValueError:
        st.warning("O carrossel precisa de pelo menos 2 diapositivos com título.")
        return MediaSelection(problem="O carrossel está incompleto.")
    previews = sv.media.carousel_preview(carousel, theme=theme, footer=footer)
    cols = st.columns(min(4, len(previews)))
    for i, image in enumerate(previews[:4]):
        cols[i].image(image, caption=f"{i + 1}/{len(previews)}", width="stretch")
    pdf = sv.media.render_carousel(carousel, theme=theme, footer=footer)
    st.download_button("Descarregar o PDF", pdf, file_name="carrossel.pdf", mime="application/pdf",
                       key=f"{key}_s_download", icon=":material/download:")
    return MediaSelection(PublishMedia("document", pdf, "carrossel.pdf", title or "Carrossel"),
                          {"slides": [s.model_dump() for s in carousel.slides], "theme": theme, "footer": footer})


def _upload_editor(key: str, kind: str) -> MediaSelection:
    types = ["png", "jpg", "jpeg", "gif"] if kind == "image" else ["mp4"]
    upload = st.file_uploader("Ficheiro", type=types, key=f"{key}_u_{kind}",
                              help="O ficheiro fica guardado só na pasta de dados da tua conta.")
    if upload is None:
        return MediaSelection(problem="Escolhe o ficheiro.")
    data = upload.getvalue()
    if kind == "video" and len(data) > MAX_VIDEO_BYTES:
        st.error("O vídeo excede 200 MB.")
        return MediaSelection(problem="Vídeo demasiado grande.")
    if kind == "image":
        st.image(data, width=320)
    else:
        st.video(data)
    return MediaSelection(PublishMedia(kind, data, upload.name, upload.name.rsplit(".", 1)[0][:100]),
                          {"original_name": upload.name[:120]})


def _poll_editor(ctx: AppContext, key: str, text: str) -> MediaSelection:
    sv = ctx.services
    if st.button("Sugerir sondagem com a IA", key=f"{key}_p_gen", icon=":material/auto_awesome:"):
        ok, result = ui.run_action(ctx, lambda: sv.media.poll_draft(ctx.engine, text),
                                   spinner=ui.ai_spinner_text(ctx, "A preparar a sondagem"))
        if ok:
            _set_poll(key, result.data.model_dump())
            st.rerun()
    question = st.text_input("Pergunta (até 140 caracteres)", key=f"{key}_p_question", max_chars=140)
    cols = st.columns(2)
    options = [cols[i % 2].text_input(f"Opção {i + 1}", key=f"{key}_p_opt{i}", max_chars=30) for i in range(4)]
    duration = st.selectbox("Duração", list(POLL_DURATIONS), format_func=POLL_DURATIONS.get, index=2,
                            key=f"{key}_p_duration")
    st.caption("O LinkedIn não permite perguntas sobre política, saúde ou outros dados sensíveis.")
    try:
        poll = PollDraft(question=question, options=[o for o in options if o.strip()], duration=duration)
    except ValueError:
        return MediaSelection(problem="A sondagem precisa de uma pergunta e de 2 a 4 opções diferentes.")
    return MediaSelection(PublishMedia("poll", poll=poll.model_dump()), {})


def media_picker(ctx: AppContext, key: str, *, text: str, stored: dict | None = None) -> MediaSelection:
    """Escolha e preparação da média. ``stored`` é a média já guardada numa publicação do calendário."""
    options = list(CHOICES)
    labels = dict(CHOICES)
    if stored and stored.get("kind", "none") != "none":
        options.insert(0, "stored")
        labels["stored"] = "Média guardada"
    choice = st.segmented_control("Média da publicação", options, format_func=labels.get, key=f"{key}_choice",
                                  default=options[0])
    choice = choice or options[0]
    if choice in CHOICE_HELP:
        st.caption(CHOICE_HELP[choice])
    if choice == "stored" and stored:
        return _stored_media(ctx, stored)
    if choice == "card":
        return _card_editor(ctx, key, text)
    if choice == "carousel":
        return _carousel_editor(ctx, key, text)
    if choice in ("image", "video"):
        return _upload_editor(key, choice)
    if choice == "poll":
        return _poll_editor(ctx, key, text)
    return MediaSelection()


def _stored_media(ctx: AppContext, stored: dict) -> MediaSelection:
    kind = stored["kind"]
    meta = stored.get("meta") or {}
    if kind == "poll":
        poll = meta.get("poll") or {}
        st.markdown(f"**Sondagem:** {poll.get('question', '')}")
        st.caption(" · ".join(poll.get("options", [])))
        return MediaSelection(PublishMedia("poll", poll=poll), meta)
    try:
        data = ctx.services.media.load_file(stored.get("file", ""))
    except DomainError as exc:
        st.warning(exc.messages[0])
        return MediaSelection(problem="O ficheiro guardado já não existe.")
    name = {"image": "imagem.png", "document": "documento.pdf", "video": "video.mp4"}[kind]
    if stored.get("file", "").endswith((".jpg", ".jpeg", ".gif")):
        name = "imagem." + stored["file"].rsplit(".", 1)[1]
    if kind == "image":
        st.image(data, width=320)
    elif kind == "video":
        st.video(data)
    else:
        st.caption(f"Documento PDF guardado ({len(data) // 1024} KB).")
    return MediaSelection(PublishMedia(kind, data, name, meta.get("title", "")), meta)


def save_media(ctx: AppContext, post_id: int, selection: MediaSelection) -> None:
    """Guarda a média escolhida numa publicação do calendário (sem publicar)."""
    if selection.media is None or selection.problem:
        return
    media = selection.media
    file_name = ""
    if media.data and media.kind in ("image", "document", "video"):
        extension = media.filename.rsplit(".", 1)[-1] if "." in media.filename else "bin"
        file_name = ctx.services.media.save_file(media.data, extension)
    meta = dict(selection.meta)
    if media.kind == "poll":
        meta["poll"] = media.poll
    if media.title:
        meta["title"] = media.title
    ctx.services.media.attach(post_id, media.kind, file_name=file_name, meta=meta)


def stored_media_of(post: Any) -> dict:
    return {"kind": post.media_kind or "none", "file": post.media_file or "", "meta": dict(post.media_meta or {})}


def publish_controls(ctx: AppContext, key: str, *, text: str, title: str, selection: MediaSelection,
                     post_id: int | None = None, post_type: str = PostType.EDUCATIONAL, objective: str = "",
                     pillar: str = "", origin: dict | None = None) -> None:
    """Botão «Publicar no LinkedIn» com as verificações de ligação e o diálogo de confirmação."""
    if not ctx.linkedin.configured:
        st.caption(":material/link_off: Para publicar diretamente, configura primeiro a aplicação LinkedIn "
                   "(docs/LINKEDIN_SETUP.md).")
        return
    if ctx.linkedin_token is None or not ctx.linkedin_sub:
        st.caption(":material/link: Liga o LinkedIn para publicar diretamente (Definições → Conta, ou entra com "
                   "o LinkedIn).")
        navigation.link("definicoes", "Ligar o LinkedIn", ":material/link:")
        return
    disabled = bool(selection.problem) or not (text.strip() or selection.kind == "poll")
    if selection.problem:
        st.caption(f":material/info: {selection.problem}")
    if st.button("Publicar no LinkedIn", type="primary", icon=":material/send:", key=f"{key}_publish",
                 disabled=disabled):
        request = PublishRequest(
            text=text, title=title, media=selection.media, media_meta=selection.meta, post_id=post_id,
            post_type=post_type, objective=objective, pillar=pillar,
            origin_provider=(origin or {}).get("provider", "manual"), origin_model=(origin or {}).get("model", ""),
            prompt_version=(origin or {}).get("prompt_version", ""),
        )
        _publish_dialog(ctx, request)


@st.dialog("Publicar no LinkedIn", width="large")
def _publish_dialog(ctx: AppContext, request: PublishRequest) -> None:
    media = request.media
    try:
        validate_media(media)
    except DomainError as exc:
        st.error(exc.messages[0])
        return
    st.markdown("**Texto**")
    st.text(request.text)
    st.caption(f"{len(request.text)} caracteres")
    if media is not None and media.kind != "none":
        st.markdown(f"**Média:** {MEDIA_KINDS.get(media.kind, media.kind)}")
        if media.kind == "image":
            st.image(media.data, width=280)
        elif media.kind == "poll":
            st.write(media.poll.get("question", ""))
            st.caption(" · ".join(media.poll.get("options", [])) + " · "
                       + POLL_DURATIONS.get(media.poll.get("duration", ""), ""))
        if media.kind in ("document", "poll"):
            st.info("Documentos e sondagens usam a API de publicações mais recente do LinkedIn. Se a tua aplicação "
                    "não tiver acesso, o LinkedIn recusa e nada é publicado.", icon=":material/info:")
    visibility = st.radio("Visibilidade", list(VISIBILITIES), format_func=VISIBILITIES.get, horizontal=True)
    confirmed = st.checkbox("Revi o texto e a média e autorizo a publicação no meu perfil do LinkedIn.")
    st.caption("A publicação fica visível de imediato e só pode ser editada ou apagada no próprio LinkedIn. "
               "Fica registada no calendário como aprovada e publicada.")
    c1, c2 = st.columns(2)
    if c1.button("Publicar agora", type="primary", disabled=not confirmed):
        request.visibility = visibility
        ok, outcome = ui.run_action(
            ctx, lambda: ctx.services.publishing.publish(ctx.linkedin_token, ctx.linkedin_sub, request),
            spinner="A publicar no LinkedIn…")
        if ok:
            ui.flash("Publicado no LinkedIn e registado no calendário." + (f" Ligação: {outcome.url}" if outcome.url
                                                                           else ""))
            st.rerun()
    if c2.button("Cancelar"):
        st.rerun()
