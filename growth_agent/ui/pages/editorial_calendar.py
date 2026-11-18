"""Página: Calendário editorial."""

from __future__ import annotations

import calendar as pycal
from datetime import date

import pandas as pd
import streamlit as st

from growth_agent.constants import (
    POST_OBJECTIVES,
    POST_STATUS_COLORS,
    POST_STATUS_LABELS,
    POST_TYPE_LABELS,
    PostStatus,
    PostType,
)
from growth_agent.db.models import ContentPost
from growth_agent.linkedin.publisher import VISIBILITIES, publish_text
from growth_agent.ui import components as ui
from growth_agent.ui.context import AppContext, require_context
from growth_agent.utils.dates import WEEKDAYS_PT, format_date, format_datetime, month_label, today_local

SELECTED_KEY = "cal_selected"
STATUS_ICONS = {
    PostStatus.DRAFT: "✎",
    PostStatus.IN_REVIEW: "◔",
    PostStatus.APPROVED: "✓",
    PostStatus.SCHEDULED: "◷",
    PostStatus.PUBLISHED: "●",
    PostStatus.ARCHIVED: "▫",
}


def _select(post_id: int) -> None:
    st.session_state[SELECTED_KEY] = post_id


def _month_nav() -> tuple[int, int]:
    today = today_local()
    year = st.session_state.setdefault("cal_year", today.year)
    month = st.session_state.setdefault("cal_month", today.month)

    def shift(delta: int) -> None:
        y, m = st.session_state["cal_year"], st.session_state["cal_month"] + delta
        if m == 0:
            y, m = y - 1, 12
        elif m == 13:
            y, m = y + 1, 1
        st.session_state["cal_year"], st.session_state["cal_month"] = y, m

    def reset() -> None:
        st.session_state["cal_year"], st.session_state["cal_month"] = today.year, today.month

    c1, c2, c3, c4 = st.columns([1, 3, 1, 1], vertical_alignment="center")
    c1.button("◀", key="cal_prev", on_click=shift, args=(-1,), help="Mês anterior")
    c2.markdown(f"### {month_label(year, month)}")
    c3.button("▶", key="cal_next", on_click=shift, args=(1,), help="Mês seguinte")
    c4.button("Hoje", key="cal_today", on_click=reset)
    return year, month


def _month_grid(ctx: AppContext) -> None:
    year, month = _month_nav()
    weeks = pycal.Calendar(firstweekday=0).monthdatescalendar(year, month)
    posts = ctx.services.content.in_range(weeks[0][0], weeks[-1][-1])
    by_day: dict[date, list[ContentPost]] = {}
    for post in posts:
        by_day.setdefault(post.planned_date, []).append(post)
    today = today_local()
    header = st.columns(7)
    for col, name in zip(header, WEEKDAYS_PT, strict=True):
        col.markdown(f"**{name}**")
    for week in weeks:
        cols = st.columns(7)
        for col, day in zip(cols, week, strict=True):
            with col, st.container(border=True, height=150):
                label = f"**{day.day}**" if day.month == month else f":gray[{day.day}]"
                if day == today:
                    label = f":blue-background[**{day.day}** hoje]"
                st.markdown(label)
                for post in by_day.get(day, []):
                    st.button(f"{STATUS_ICONS[post.status]} {post.title[:28]}", key=f"cal_post_{post.id}",
                              type="tertiary", on_click=_select, args=(post.id,),
                              help=f"{POST_STATUS_LABELS[post.status]} — clica para abrir")
    st.caption("Legenda: " + " · ".join(f"{STATUS_ICONS[s]} {POST_STATUS_LABELS[s]}" for s in PostStatus))


def _posts_table(posts: list[ContentPost], key: str) -> None:
    if not posts:
        st.caption("Sem publicações para mostrar.")
        return
    df = pd.DataFrame([{
        "id": p.id,
        "Título": p.title,
        "Estado": POST_STATUS_LABELS[p.status],
        "Data planeada": format_date(p.planned_date),
        "Publicada em": format_date(p.published_date),
        "Tipo": POST_TYPE_LABELS.get(p.post_type, p.post_type),
        "Pilar": p.pillar or "—",
        "Atualizada": format_datetime(p.updated_at),
    } for p in posts])
    ids = [int(v) for v in df["id"]]

    def on_select() -> None:
        state = st.session_state.get(key)
        rows = state.selection.rows if state is not None else []
        if rows:
            _select(ids[rows[0]])

    st.dataframe(df, hide_index=True, column_config={"id": None}, on_select=on_select,
                 selection_mode="single-row", key=key)


def _new_post_form(ctx: AppContext) -> None:
    with st.form("cal_new_post", clear_on_submit=True):
        title = st.text_input("Título interno *", max_chars=150)
        content = st.text_area("Conteúdo *", height=200, max_chars=10000)
        c1, c2, c3 = st.columns(3)
        post_type = c1.selectbox("Tipo", list(PostType), format_func=lambda v: POST_TYPE_LABELS[v])
        objective = c2.selectbox("Objetivo", POST_OBJECTIVES)
        pillar = c3.selectbox("Pilar", ["(sem pilar)", *ctx.services.strategy.pillars()])
        c1, c2 = st.columns(2)
        planned = c1.date_input("Data planeada (opcional)", value=None, format="DD/MM/YYYY")
        status = c2.selectbox("Estado inicial", [PostStatus.DRAFT, PostStatus.IN_REVIEW],
                              format_func=lambda v: POST_STATUS_LABELS[v])
        if st.form_submit_button("Criar publicação", type="primary", icon=":material/add:"):
            data = {"title": title, "content": content, "post_type": post_type, "objective": objective,
                    "pillar": "" if pillar == "(sem pilar)" else pillar}
            ok, post = ui.run_action(ctx, lambda: ctx.services.content.create(data, status=status, planned_date=planned))
            if ok:
                _select(post.id)
                ui.flash(f"Publicação «{post.title}» criada.")
                st.rerun()


def _publish_section(ctx: AppContext, post: ContentPost) -> None:
    """Publicação direta no LinkedIn: só para publicações aprovadas, com LinkedIn ligado e confirmação explícita."""
    if post.status not in (PostStatus.APPROVED, PostStatus.SCHEDULED):
        if post.status != PostStatus.PUBLISHED:
            st.caption(":material/info: Para publicar diretamente no LinkedIn, aprova primeiro a publicação.")
        return
    if not ctx.linkedin.configured:
        st.caption(":material/link_off: Publicação direta disponível depois de configurares o LinkedIn "
                   "(docs/LINKEDIN_SETUP.md).")
        return
    if ctx.linkedin_token is None or not ctx.linkedin_sub:
        st.caption(":material/link: Liga o LinkedIn em Definições → Conta para publicar diretamente.")
        return
    if st.button("Publicar no LinkedIn", type="primary", icon=":material/send:", key=f"cal_li_publish_{post.id}"):
        _publish_dialog(ctx, post)


@st.dialog("Publicar no LinkedIn", width="large")
def _publish_dialog(ctx: AppContext, post: ContentPost) -> None:
    st.text(post.content)
    st.caption(f"{len(post.content)} caracteres")
    visibility = st.radio("Visibilidade", list(VISIBILITIES), format_func=VISIBILITIES.get, horizontal=True)
    confirmed = st.checkbox("Revi o texto e autorizo a publicação no meu perfil do LinkedIn.")
    st.caption("A publicação fica visível de imediato e só pode ser editada ou apagada no próprio LinkedIn.")
    c1, c2 = st.columns(2)
    if c1.button("Publicar agora", type="primary", disabled=not confirmed):
        def publish() -> str:
            result = publish_text(ctx.linkedin_token, ctx.linkedin_sub, post.content, visibility=visibility)
            ctx.services.content.change_status(post.id, PostStatus.PUBLISHED, published_date=today_local(),
                                               published_url=result.url)
            return result.url
        ok, url = ui.run_action(ctx, publish, spinner="A publicar no LinkedIn…")
        if ok:
            ui.flash("Publicado no LinkedIn e marcado como publicado no calendário." + (f" Ligação: {url}" if url else ""))
            st.rerun()
    if c2.button("Cancelar"):
        st.rerun()


@st.dialog("Eliminar publicação")
def _confirm_delete(ctx: AppContext, post: ContentPost) -> None:
    st.write(f"Tens a certeza de que queres eliminar «{post.title}»? As métricas registadas também serão eliminadas. "
             "Esta ação não pode ser anulada.")
    c1, c2 = st.columns(2)
    if c1.button("Eliminar definitivamente", type="primary"):
        ok, _ = ui.run_action(ctx, lambda: ctx.services.content.delete(post.id))
        if ok:
            st.session_state.pop(SELECTED_KEY, None)
            ui.flash("Publicação eliminada.")
            st.rerun()
    if c2.button("Cancelar"):
        st.rerun()


def _detail(ctx: AppContext, post_id: int) -> None:
    sv = ctx.services
    try:
        post = sv.content.get(post_id)
    except Exception:  # noqa: BLE001 — a publicação pode ter sido eliminada noutra ação
        st.session_state.pop(SELECTED_KEY, None)
        return
    with st.container(border=True):
        head, close = st.columns([6, 1])
        head.markdown(f"### {post.title}")
        if close.button("Fechar", key="cal_close"):
            st.session_state.pop(SELECTED_KEY, None)
            st.rerun()
        ui.badge(POST_STATUS_LABELS[post.status], POST_STATUS_COLORS[post.status])
        ui.stored_origin_caption(post.provider, post.model)
        if post.status == PostStatus.SCHEDULED and post.planned_date and post.planned_date < today_local():
            st.warning("A data planeada já passou. Se já publicaste no LinkedIn, marca como «Publicada manualmente».",
                       icon=":material/schedule:")

        editable = post.status not in (PostStatus.PUBLISHED, PostStatus.ARCHIVED)
        tab_edit, tab_status, tab_copy, tab_metrics = st.tabs(["Editar", "Estado", "Publicar / copiar", "Métricas manuais"])
        with tab_edit:
            if not editable:
                st.info("Publicações publicadas ou arquivadas não podem ser editadas. Restaura-a para rascunho se "
                        "precisares de a alterar.")
                st.text(post.content)
            else:
                with st.form(f"cal_edit_{post.id}"):
                    title = st.text_input("Título interno *", value=post.title, max_chars=150)
                    content = st.text_area("Conteúdo *", value=post.content, height=260, max_chars=10000)
                    c1, c2, c3 = st.columns(3)
                    types = list(PostType)
                    post_type = c1.selectbox("Tipo", types, index=types.index(PostType(post.post_type)),
                                             format_func=lambda v: POST_TYPE_LABELS[v])
                    objective = c2.text_input("Objetivo", value=post.objective, max_chars=150)
                    pillar = c3.text_input("Pilar", value=post.pillar, max_chars=200)
                    planned = st.date_input("Data planeada", value=post.planned_date, format="DD/MM/YYYY",
                                            help="Deixa vazio para retirar a data (não é possível em publicações planeadas).")
                    if st.form_submit_button("Guardar alterações", type="primary", icon=":material/save:"):
                        data = {"title": title, "content": content, "post_type": post_type, "objective": objective,
                                "pillar": pillar}
                        ok, result = ui.run_action(ctx, lambda: sv.content.update(post.id, data, planned_date=planned))
                        if ok:
                            if result.returned_to_review:
                                ui.flash("Alterações guardadas. Como o texto de uma publicação aprovada mudou, voltou ao "
                                         "estado «Em revisão».", "warning")
                            else:
                                ui.flash("Alterações guardadas.")
                            st.rerun()
        with tab_status:
            allowed = sv.content.allowed_transitions(post.status)
            if not allowed:
                st.caption("Não há mudanças de estado disponíveis.")
            else:
                target = st.selectbox("Novo estado", allowed, format_func=lambda v: POST_STATUS_LABELS[v],
                                      key=f"cal_target_{post.id}")
                planned = published = None
                url = ""
                if target == PostStatus.SCHEDULED:
                    planned = st.date_input("Data planeada *", value=post.planned_date or today_local(),
                                            format="DD/MM/YYYY", key=f"cal_sched_{post.id}")
                if target == PostStatus.PUBLISHED:
                    published = st.date_input("Data em que foi publicada no LinkedIn *", value=today_local(),
                                              max_value=today_local(), format="DD/MM/YYYY", key=f"cal_pub_{post.id}")
                    url = st.text_input("URL da publicação (opcional)", key=f"cal_url_{post.id}", max_chars=300)
                    st.caption("A publicação é feita por ti, manualmente, no LinkedIn. Aqui apenas registas que aconteceu.")
                if st.button("Mudar estado", type="primary", key=f"cal_change_{post.id}"):
                    ok, _ = ui.run_action(ctx, lambda: sv.content.change_status(
                        post.id, target, planned_date=planned, published_date=published, published_url=url))
                    if ok:
                        ui.flash(f"Estado alterado para «{POST_STATUS_LABELS[target]}».")
                        st.rerun()
            st.caption(f"Criada em {format_datetime(post.created_at)} · atualizada em {format_datetime(post.updated_at)}")
        with tab_copy:
            _publish_section(ctx, post)
            st.caption("Ou copia o texto e publica-o manualmente no LinkedIn.")
            st.code(post.content, language=None, wrap_lines=True)
        with tab_metrics:
            if post.status != PostStatus.PUBLISHED:
                st.caption("As métricas só podem ser registadas depois de marcares a publicação como publicada.")
            else:
                metrics = sv.content.metrics(post.id)
                if metrics:
                    st.dataframe(pd.DataFrame([{
                        "Data": format_date(m.recorded_on), "Impressões": m.impressions, "Reações": m.reactions,
                        "Comentários": m.comments} for m in metrics]), hide_index=True)
                with st.form(f"cal_metric_{post.id}", clear_on_submit=True):
                    st.caption("Introduz os valores que vês no LinkedIn. A aplicação não os recolhe automaticamente.")
                    c1, c2, c3, c4 = st.columns(4)
                    recorded = c1.date_input("Data", value=today_local(), max_value=today_local(), format="DD/MM/YYYY")
                    impressions = c2.number_input("Impressões", min_value=0, step=1)
                    reactions = c3.number_input("Reações", min_value=0, step=1)
                    comments = c4.number_input("Comentários", min_value=0, step=1)
                    if st.form_submit_button("Registar métricas", icon=":material/add_chart:"):
                        ok, _ = ui.run_action(ctx, lambda: sv.content.add_metric(
                            post.id, recorded_on=recorded, impressions=int(impressions), reactions=int(reactions),
                            comments=int(comments)))
                        if ok:
                            ui.flash("Métricas registadas.")
                            st.rerun()
        if st.button("Eliminar publicação", icon=":material/delete:", key=f"cal_delete_{post.id}"):
            _confirm_delete(ctx, post)


def render() -> None:
    ctx = require_context()
    sv = ctx.services
    ui.page_header("Calendário editorial", "Organiza as publicações por data e estado. A publicação no LinkedIn é "
                                           "sempre feita manualmente.")
    overdue = sv.content.overdue()
    if overdue:
        st.warning(f"{len(overdue)} publicação(ões) planeada(s) com data já passada: "
                   + ", ".join(p.title for p in overdue[:3]), icon=":material/schedule:")

    selected = st.session_state.get(SELECTED_KEY)
    if selected:
        _detail(ctx, selected)

    tab_cal, tab_list, tab_future, tab_history, tab_new = st.tabs(
        ["Calendário", "Lista", "Próximas", "Histórico", "Nova publicação"])
    with tab_cal:
        _month_grid(ctx)
    with tab_list:
        c1, c2 = st.columns([2, 3])
        statuses = ui.multiselect(c1, "Estados", list(PostStatus), format_func=lambda v: POST_STATUS_LABELS[v],
                                  key="cal_filter_status")
        search = c2.text_input("Pesquisar", key="cal_search", placeholder="Título ou conteúdo")
        _posts_table(sv.content.list(statuses=statuses or None, search=search), "cal_table_all")
    with tab_future:
        _posts_table(sv.content.upcoming(limit=50), "cal_table_future")
    with tab_history:
        st.caption("Publicações marcadas como publicadas manualmente ou arquivadas.")
        _posts_table(sv.content.history(), "cal_table_history")
    with tab_new:
        _new_post_form(ctx)
