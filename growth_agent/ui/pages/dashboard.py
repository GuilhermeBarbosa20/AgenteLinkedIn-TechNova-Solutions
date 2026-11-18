"""Página: Dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from growth_agent.constants import POST_STATUS_LABELS, STAGE_LABELS, STAGE_ORDER
from growth_agent.ui import components as ui
from growth_agent.ui import navigation
from growth_agent.ui.context import require_context
from growth_agent.utils.dates import format_date

PERIODS = {"7 dias": 7, "30 dias": 30, "90 dias": 90, "Tudo": None}


def _chart_layout(fig, height: int = 320):  # noqa: ANN001, ANN202
    fig.update_layout(height=height, margin={"l": 0, "r": 10, "t": 10, "b": 0}, showlegend=True,
                      legend={"orientation": "h", "y": -0.2}, xaxis_title=None, yaxis_title=None)
    return fig


def render() -> None:
    ctx = require_context()
    sv = ctx.services
    ui.page_header("Dashboard", "Visão geral da atividade de marketing e vendas, calculada a partir dos dados guardados "
                                "nesta aplicação.")
    if sv.dashboard.is_empty():
        ui.empty_state(
            "Ainda não há dados para analisar",
            "Começa por configurar o perfil, criar uma publicação ou importar potenciais clientes. "
            "O dashboard mostra apenas valores calculados a partir dos teus dados — nunca valores estimados.",
            page="perfil" if sv.profile.get() is None else "prospecao",
            link_label="Começar agora",
        )
        return

    label = st.segmented_control("Período", list(PERIODS), default="30 dias", required=True, key="dash_period")
    days = PERIODS[label or "30 dias"]
    m = sv.dashboard.metrics(days)
    period_text = "no período" if days else "desde o início"

    st.markdown("##### Marketing e prospeção")
    c = st.columns(4)
    c[0].metric("Publicações criadas", m.posts_created, border=True,
                help=f"Publicações criadas {period_text}, incluindo arquivadas.")
    c[1].metric("Publicações planeadas", m.posts_scheduled, border=True,
                help="Publicações no estado «Planeada» com data igual ou posterior a hoje.")
    c[2].metric("Empresas importadas", m.prospects_imported, border=True,
                help=f"Potenciais clientes adicionados {period_text}.")
    c[3].metric("Empresas qualificadas", m.prospects_qualified, border=True,
                help="Última pontuação igual ou superior ao limiar de qualificação (Definições).")

    st.markdown("##### Vendas")
    c = st.columns(4)
    c[0].metric("Mensagens preparadas", m.messages_prepared, border=True,
                help=f"Mensagens criadas {period_text}, excluindo descartadas. Enviadas manualmente: {m.messages_sent}.")
    c[1].metric("Oportunidades ativas", m.opportunities_active, border=True,
                help="Oportunidades em fases anteriores a Ganho/Perdido (valor atual, não depende do período).")
    c[2].metric("Reuniões registadas", m.meetings, border=True,
                help=f"Interações do tipo «Reunião» {period_text}.")
    win = f"Taxa de ganho: {m.win_rate:.0f}%".replace(".", ",") if m.win_rate is not None else "Sem fecho no período"
    c[3].metric("Oportunidades ganhas", m.opportunities_won, border=True, delta=win, delta_color="off",
                delta_arrow="off", help="Oportunidades que passaram a «Ganho» no período. Taxa = ganhas ÷ (ganhas + perdidas).")

    left, right = st.columns(2)
    with left, st.container(border=True):
        st.markdown("**Oportunidades por fase** (situação atual)")
        dist = pd.DataFrame({
            "Fase": [STAGE_LABELS[s] for s in STAGE_ORDER],
            "Oportunidades": [m.stage_distribution.get(s.value, 0) for s in STAGE_ORDER],
        })
        if dist["Oportunidades"].sum() == 0:
            st.caption("Ainda não há oportunidades no CRM.")
        else:
            fig = px.bar(dist, x="Oportunidades", y="Fase", orientation="h", text="Oportunidades")
            fig.update_yaxes(categoryorder="array", categoryarray=list(reversed(dist["Fase"])))
            st.plotly_chart(_chart_layout(fig), config={"displayModeBar": False})
        if m.pipeline_value:
            st.caption(f"Valor estimado em fases ativas: {m.pipeline_value:,.0f} €".replace(",", " "))
    with right, st.container(border=True):
        st.markdown("**Evolução das atividades** (últimas 8 semanas)")
        weeks = sv.dashboard.weekly_activity(8)
        activity = pd.DataFrame({
            "Semana": [format_date(w.week)[:5] for w in weeks] * 3,
            "Quantidade": [w.posts_created for w in weeks] + [w.messages_sent for w in weeks]
            + [w.interactions for w in weeks],
            "Atividade": ["Publicações criadas"] * len(weeks) + ["Mensagens enviadas"] * len(weeks)
            + ["Interações registadas"] * len(weeks),
        })
        fig = px.bar(activity, x="Semana", y="Quantidade", color="Atividade", barmode="group")
        st.plotly_chart(_chart_layout(fig), config={"displayModeBar": False})

    left, right = st.columns(2)
    with left, st.container(border=True):
        st.markdown("**Distribuição das pontuações** (Lead Scoring)")
        scores = sv.dashboard.score_distribution()
        if sum(scores.values()) == 0:
            st.caption("Ainda não há potenciais clientes pontuados.")
        else:
            fig = px.bar(pd.DataFrame({"Intervalo": list(scores), "Potenciais clientes": list(scores.values())}),
                         x="Intervalo", y="Potenciais clientes", text="Potenciais clientes")
            st.plotly_chart(_chart_layout(fig, 260), config={"displayModeBar": False})
    with right, st.container(border=True):
        st.markdown("**Métricas do LinkedIn** (introduzidas manualmente)")
        manual = sv.dashboard.manual_linkedin_metrics()
        if manual is None:
            st.caption("A aplicação não se liga ao LinkedIn. Para acompanhar impressões e reações, regista-as "
                       "manualmente nas publicações marcadas como publicadas (Calendário editorial).")
        else:
            mc = st.columns(3)
            mc[0].metric("Impressões", f"{manual.impressions:,}".replace(",", " "))
            mc[1].metric("Reações", manual.reactions)
            mc[2].metric("Comentários", manual.comments)
            st.caption(f"Soma do registo mais recente de {manual.posts_with_metrics} publicação(ões). "
                       "Valores introduzidos pelo utilizador, não recolhidos automaticamente.")

    st.markdown("##### O que precisa de atenção")
    t1, t2, t3 = st.columns(3)
    with t1, st.container(border=True):
        st.markdown("**Próximas publicações**")
        posts = sv.content.upcoming(limit=5)
        if not posts:
            st.caption("Sem publicações com data futura.")
        for p in posts:
            st.markdown(f"- {format_date(p.planned_date)} · {p.title}  \n  :gray[{POST_STATUS_LABELS[p.status]}]")
        navigation.link("calendario", "Abrir calendário", ":material/calendar_month:")
    with t2, st.container(border=True):
        st.markdown("**Seguimentos em atraso**")
        overdue = sv.crm.overdue()
        if not overdue:
            st.caption("Sem seguimentos em atraso.")
        for r in overdue[:5]:
            st.markdown(f"- :red[{format_date(r.follow_up_date)}] · {r.company_name}  \n  :gray[{r.next_action or '—'}]")
        navigation.link("crm", "Abrir CRM", ":material/view_kanban:")
    with t3, st.container(border=True):
        st.markdown("**Prioritários sem oportunidade**")
        _, priority = sv.settings.thresholds()
        rows = [r for r in sv.prospects.rows() if r.score is not None and r.score >= priority and not r.opportunity_stage]
        if not rows:
            st.caption("Todos os potenciais clientes prioritários já estão no CRM.")
        for r in rows[:5]:
            st.markdown(f"- {r.company_name} · **{r.score}**/100")
        navigation.link("prospecao", "Abrir prospeção", ":material/travel_explore:")

    st.caption("Todos os valores resultam dos dados guardados neste espaço. Não existem métricas estimadas nem "
               "recolhidas do LinkedIn.")
