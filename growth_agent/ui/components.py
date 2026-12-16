"""Componentes visuais reutilizáveis e tratamento uniforme de erros na interface."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from typing import Any

import streamlit as st

from growth_agent.ai.base import AIError, AIErrorCode
from growth_agent.ai.engine import Origin
from growth_agent.constants import AIMode
from growth_agent.db import DatabaseBusyError, DatabaseError
from growth_agent.services.errors import DomainError
from growth_agent.services.quality_checks import QualityReport
from growth_agent.ui import navigation
from growth_agent.ui.context import AppContext, provider_status

logger = logging.getLogger(__name__)

_FLASH_KEY = "_flash_messages"
_PENDING_KEY = "_pending_widget_values"
_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


# --- Mensagens entre execuções ----------------------------------------------------------

def flash(message: str, kind: str = "success") -> None:
    st.session_state.setdefault(_FLASH_KEY, []).append((kind, message))


def show_flash() -> None:
    for kind, message in st.session_state.pop(_FLASH_KEY, []):
        icon = {"success": ":material/check_circle:", "warning": ":material/warning:", "info": ":material/info:",
                "error": ":material/error:"}.get(kind)
        getattr(st, kind if kind in {"success", "warning", "info", "error"} else "info")(message, icon=icon)


_KEEP_KEYS = {"auth_user_id", "linkedin_session", _FLASH_KEY}


def reset_page_state() -> None:
    """Limpa o estado das páginas (ex.: ao mudar de espaço), mantendo a sessão do utilizador e as mensagens."""
    for key in list(st.session_state):
        if key not in _KEEP_KEYS and not str(key).startswith("set_"):
            del st.session_state[key]


def set_pending(key: str, value: Any) -> None:
    """Define o valor de um widget na próxima execução (os widgets não podem ser alterados depois de criados)."""
    st.session_state.setdefault(_PENDING_KEY, {})[key] = value


def apply_pending() -> None:
    for key, value in st.session_state.pop(_PENDING_KEY, {}).items():
        st.session_state[key] = value


# --- Texto seguro -------------------------------------------------------------------------------

def safe_markdown(text: str) -> None:
    """Apresenta texto gerado/importado sem HTML, sem imagens remotas e sem ligações clicáveis."""
    cleaned = _IMAGE_RE.sub("[imagem removida]", text or "")
    cleaned = _LINK_RE.sub(r"\1 (\2)", cleaned)
    st.markdown(cleaned)


_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()#+\-.!|<>~])")


def escape_markdown(text: str) -> str:
    return _MD_SPECIAL.sub(r"\\\1", text)


MULTI_PLACEHOLDER = "Escolhe uma ou mais opções"


def multiselect(container, label: str, options, **kwargs):  # noqa: ANN001, ANN201
    """Multiselect com o texto de ajuda em português (o Streamlit usa inglês por defeito)."""
    kwargs.setdefault("placeholder", MULTI_PLACEHOLDER)
    return container.multiselect(label, options, **kwargs)


def field(label: str, value: str | None) -> None:
    """Rótulo e valor numa linha; o valor (dados do utilizador) é escapado para não ser interpretado."""
    shown = escape_markdown(value) if value else ":gray[— sem informação]"
    st.markdown(f"**{label}:** {shown}")


# --- Estrutura das páginas -----------------------------------------------------------------------

def page_header(title: str, subtitle: str | None = None) -> None:
    apply_pending()
    st.title(title)
    if subtitle:
        st.caption(subtitle)
    show_flash()


def empty_state(title: str, text: str, *, page: str | None = None, link_label: str | None = None,
                icon: str = ":material/inbox:") -> None:
    with st.container(border=True):
        st.markdown(f"#### {title}")
        st.write(text)
        if page:
            navigation.link(page, link_label, icon)


def require_profile(ctx: AppContext) -> None:
    if ctx.services.profile.get() is None:
        empty_state(
            "Configura primeiro o teu perfil",
            "O perfil é o contexto de todas as recomendações da IA e do Lead Scoring. Demora poucos minutos.",
            page="perfil",
            link_label="Ir para o perfil",
            icon=":material/apartment:",
        )
        st.stop()


def badge(label: str, color: str = "blue", icon: str | None = None) -> None:
    st.badge(label, color=color, icon=icon)  # type: ignore[arg-type]


def origin_caption(origin: Origin | dict | None) -> None:
    if origin is None:
        return
    if isinstance(origin, dict):
        origin = Origin(**origin)
    icon = ":material/science:" if origin.is_demo else ":material/memory:"
    st.caption(f"{icon} {origin.label}")


def stored_origin_caption(provider: str, model: str) -> None:
    if provider == "demo":
        st.caption(":material/science: Conteúdo criado com respostas predefinidas (modo de demonstração).")
    elif provider == "local":
        st.caption(f":material/memory: Gerado pela IA local ({model}) e revisto pelo utilizador.")
    else:
        st.caption(":material/edit: Criado manualmente.")


def quality_box(report: QualityReport, *, char_limit: int) -> None:
    st.caption(f"{report.characters} / {char_limit} caracteres · {report.hashtags} hashtags · {report.emojis} emojis")
    for warning in report.warnings:
        st.warning(warning.message, icon=":material/rule:")


def feedback_widget(ctx: AppContext, generation_id: int | None, key: str) -> None:
    if generation_id is None:
        return

    def _save() -> None:
        value = st.session_state.get(f"fb_{key}_{generation_id}")
        if value is None:
            return
        try:
            ctx.services.generations.rate(generation_id, 1 if value == 1 else -1)
        except DomainError as exc:
            logger.warning("Avaliação não guardada: %s", exc)

    cols = st.columns([1, 4])
    with cols[0]:
        st.feedback("thumbs", key=f"fb_{key}_{generation_id}", on_change=_save)
    with cols[1]:
        st.caption("Avalia este resultado. As avaliações alimentam a secção «Qualidade da IA» nas Definições.")


# --- Execução de ações com tratamento de erros ------------------------------------------------------

def show_ai_error(ctx: AppContext, exc: AIError) -> None:
    st.error(exc.user_message, icon=":material/error:")
    if ctx.config.ai_mode != AIMode.DEMO and exc.code in {AIErrorCode.NOT_RUNNING, AIErrorCode.MODEL_MISSING,
                                                          AIErrorCode.NOT_CONFIGURED}:
        st.info("Nada foi guardado. Podes tentar novamente ou mudar para o modo de demonstração nas Definições "
                "(as respostas passam a ser predefinidas e identificadas como tal).", icon=":material/info:")
        navigation.link("definicoes", "Abrir Definições", ":material/settings:")
    elif exc.retryable:
        st.info("Nada foi guardado. Tenta novamente.", icon=":material/refresh:")


def run_action(ctx: AppContext, fn: Callable[[], Any], *, spinner: str | None = None) -> tuple[bool, Any]:
    """Executa uma ação e mostra erros compreensíveis. Devolve (sucesso, resultado)."""
    try:
        if spinner:
            with st.spinner(spinner, show_time=True):
                return True, fn()
        return True, fn()
    except AIError as exc:
        show_ai_error(ctx, exc)
    except DomainError as exc:
        for message in exc.messages:
            st.error(message, icon=":material/error:")
    except DatabaseBusyError as exc:
        st.error(exc.user_message, icon=":material/hourglass_top:")
    except DatabaseError as exc:
        logger.error("Erro de base de dados: %s", exc)
        st.error(exc.user_message, icon=":material/error:")
    return False, None


def ai_spinner_text(ctx: AppContext, action: str) -> str:
    if ctx.config.ai_mode == AIMode.LOCAL:
        return f"{action} com a IA local ({ctx.config.ollama_model})… pode demorar alguns segundos."
    if ctx.config.ai_mode == AIMode.CLAUDE:
        return f"{action} com o Claude ({ctx.config.claude_model})… pode demorar alguns segundos."
    return f"{action} (modo de demonstração)…"


# --- Barra lateral ---------------------------------------------------------------------------------

def sidebar(ctx: AppContext) -> None:
    from growth_agent.ui.context import end_session  # importação local: evita ciclo com o contexto

    with st.sidebar:
        name_col, out_col = st.columns([3, 1], vertical_alignment="center")
        name_col.markdown(f"**{escape_markdown(ctx.user.display_name)}**")
        if out_col.button("", icon=":material/logout:", key="sidebar_logout", help="Terminar sessão"):
            end_session()
            st.rerun()
        st.caption("Protótipo local · LinkedIn, marketing e prospeção")
        if ctx.is_demo_workspace:
            st.warning("Dados fictícios de demonstração", icon=":material/science:")
        else:
            st.info("Espaço: os meus dados", icon=":material/folder:")
        status = provider_status(ctx.config)
        if ctx.config.ai_mode == AIMode.DEMO:
            st.info("Modo de demonstração — respostas predefinidas", icon=":material/smart_toy:")
        elif status.available and ctx.config.ai_mode == AIMode.CLAUDE:
            st.success(f"Claude — {status.model} (pago, envia dados à Anthropic)", icon=":material/psychology:")
        elif status.available:
            st.success(f"IA local — {status.model}", icon=":material/memory:")
        else:
            st.error("Claude indisponível" if ctx.config.ai_mode == AIMode.CLAUDE else "IA local indisponível",
                     icon=":material/cloud_off:")
            st.caption(status.message)
        if ctx.linkedin_token is not None:
            st.success("LinkedIn ligado nesta sessão", icon=":material/link:")
        navigation.link("definicoes", "Alterar nas Definições", ":material/tune:")
        st.caption("Nada é publicado nem enviado sem a tua confirmação explícita.")
        if ctx.store.last_error:
            st.warning(ctx.store.last_error, icon=":material/warning:")
