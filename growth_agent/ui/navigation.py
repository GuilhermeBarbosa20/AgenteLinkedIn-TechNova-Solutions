"""Definição das páginas e navegação entre módulos."""

from __future__ import annotations

from collections.abc import Callable

import streamlit as st

PAGES: dict[str, st.Page] = {}

# (chave/url, título, ícone, secção)
PAGE_DEFS: list[tuple[str, str, str, str]] = [
    ("dashboard", "Dashboard", ":material/dashboard:", "Início"),
    ("perfil", "Perfil", ":material/badge:", "Início"),
    ("agente", "Agente IA", ":material/smart_toy:", "Marketing"),
    ("estrategia", "Estratégia IA", ":material/insights:", "Marketing"),
    ("conteudos", "Criador de conteúdos", ":material/edit_note:", "Marketing"),
    ("calendario", "Calendário editorial", ":material/calendar_month:", "Marketing"),
    ("linkedin", "Análise LinkedIn", ":material/monitoring:", "Marketing"),
    ("prospecao", "Prospeção B2B", ":material/travel_explore:", "Vendas"),
    ("mensagens", "Mensagens comerciais", ":material/mail:", "Vendas"),
    ("crm", "CRM", ":material/view_kanban:", "Vendas"),
    ("assistente", "Assistente IA", ":material/forum:", "IA e sistema"),
    ("definicoes", "Definições", ":material/settings:", "IA e sistema"),
]


def _renderers() -> dict[str, Callable[[], None]]:
    from growth_agent.ui.pages import (
        agent,
        assistant,
        content,
        crm,
        dashboard,
        editorial_calendar,
        linkedin_insights,
        messages,
        profile,
        prospects,
        settings,
        strategy,
    )

    return {
        "dashboard": dashboard.render,
        "perfil": profile.render,
        "agente": agent.render,
        "estrategia": strategy.render,
        "conteudos": content.render,
        "calendario": editorial_calendar.render,
        "linkedin": linkedin_insights.render,
        "prospecao": prospects.render,
        "mensagens": messages.render,
        "crm": crm.render,
        "assistente": assistant.render,
        "definicoes": settings.render,
    }


def build_pages() -> dict[str, list[st.Page]]:
    renderers = _renderers()
    PAGES.clear()
    sections: dict[str, list[st.Page]] = {}
    for key, title, icon, section in PAGE_DEFS:
        page = st.Page(renderers[key], title=title, icon=icon, url_path=key, default=key == "dashboard")
        PAGES[key] = page
        sections.setdefault(section, []).append(page)
    return sections


def link(key: str, label: str | None = None, icon: str | None = None) -> None:
    """Ligação para outra página (ignorada fora da navegação, por exemplo em testes de uma página isolada)."""
    page = PAGES.get(key)
    if page is None:
        return
    title = next((t for k, t, _i, _s in PAGE_DEFS if k == key), key)
    st.page_link(page, label=label or title, icon=icon)


def go(key: str) -> None:
    page = PAGES.get(key)
    if page is not None:
        st.switch_page(page)
