"""Página: Análise LinkedIn — plano de publicações, desempenho, hashtags, rede e importação de dados oficiais."""

from __future__ import annotations

from dataclasses import asdict
from datetime import timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from growth_agent.ai.engine import Origin
from growth_agent.constants import PostType
from growth_agent.linkedin.export_import import analytics_template_csv, parse_analytics_file, parse_export_zip
from growth_agent.schemas.ai_outputs import ContentPlanOutput
from growth_agent.ui import components as ui
from growth_agent.ui import navigation
from growth_agent.ui.context import AppContext, require_context
from growth_agent.utils.dates import WEEKDAYS_PT, format_date, today_local

PLAN_KEY = "li_plan"
ANALYSIS_KEY = "li_analysis"
ORIGIN_LABELS = {"dados": ("Baseado nos teus dados", "green"), "perfil": ("Baseado no perfil", "blue"),
                 "ia": ("Hipótese da IA", "violet")}


def _no_data(text: str) -> None:
    ui.empty_state("Ainda não há dados do LinkedIn", text + " Importa os ficheiros no separador «Importar dados».",
                   icon=":material/upload_file:")


# --- Plano de publicações -------------------------------------------------------------------------------

def _plan_tab(ctx: AppContext) -> None:
    sv = ctx.services
    st.caption("A IA propõe temas e formatos com base no perfil, na estratégia e no desempenho das tuas publicações; "
               "a aplicação distribui-as pelos teus melhores dias da semana.")
    c1, c2, c3 = st.columns(3)
    per_week = c1.slider("Publicações por semana", 1, 7, 3, key="li_ppw",
                         help="7 = uma por dia. Para a maioria dos perfis, 2 a 3 por semana é sustentável.")
    weeks = c2.slider("Semanas", 1, 4, 2, key="li_weeks")
    start = c3.date_input("Começar em", value=today_local() + timedelta(days=1), min_value=today_local(),
                          format="DD/MM/YYYY", key="li_start")
    best = [WEEKDAYS_PT[d] for d in sv.linkedin.best_weekdays(min(per_week, 7))]
    st.caption(f"Dias propostos: {', '.join(best)} (dias com pelo menos 2 publicações nas tuas estatísticas, "
               "completados com terça, quarta e quinta)." if sv.linkedin.has_reliable_weekdays()
               else f"Dias propostos: {', '.join(best)} (por defeito: ainda não há publicações suficientes por dia da "
               "semana para decidir com dados).")
    if st.button("Gerar plano", type="primary", icon=":material/auto_awesome:"):
        ok, result = ui.run_action(ctx, lambda: sv.insights.generate_plan(ctx.engine, posts_per_week=per_week,
                                                                          weeks=weeks),
                                   spinner=ui.ai_spinner_text(ctx, "A preparar o plano"))
        if ok:
            st.session_state[PLAN_KEY] = {"data": result.data.model_dump(), "origin": asdict(result.origin),
                                          "per_week": per_week}
            st.rerun()

    saved = st.session_state.get(PLAN_KEY)
    if not saved:
        return
    plan = ContentPlanOutput.model_validate(saved["data"])
    origin = Origin(**saved["origin"])
    ui.origin_caption(origin)
    ui.feedback_widget(ctx, origin.generation_id, "plan")
    scheduled = sv.insights.schedule(plan, posts_per_week=saved["per_week"], start=start)
    for note in plan.notes:
        st.caption(f":material/info: {note}")
    selected: list[int] = []
    for i, entry in enumerate(scheduled):
        item = entry.item
        with st.container(border=True):
            a, b = st.columns([5, 2])
            if a.checkbox(f"**{format_date(entry.planned_date)} ({WEEKDAYS_PT[entry.planned_date.weekday()]})** · "
                          f"{ui.escape_markdown(item.theme)}", value=True, key=f"li_plan_sel_{i}"):
                selected.append(i)
            label, color = ORIGIN_LABELS[item.origin]
            with b:
                ui.badge(label, color)
            st.caption(f"{sv.insights.type_label(item.post_type)} · {item.objective or '—'}")
            if item.hook:
                st.markdown("Primeira linha sugerida:")
                st.text(item.hook)
            if item.reason:
                st.caption(f"Porquê: {item.reason}")
            if st.button("Escrever no criador de conteúdos", key=f"li_plan_write_{i}", icon=":material/edit:"):
                ui.set_pending("cc_topic", item.theme[:200])
                ui.set_pending("cc_type", PostType(item.post_type))
                navigation.go("conteudos")
    if st.button(f"Criar {len(selected)} rascunho(s) no calendário", type="primary", icon=":material/event:",
                 disabled=not selected):
        ok, posts = ui.run_action(ctx, lambda: sv.insights.create_drafts(
            [scheduled[i] for i in selected], provider=origin.provider, model=origin.model,
            prompt_version=origin.prompt_version))
        if ok:
            st.session_state.pop(PLAN_KEY, None)
            ui.flash(f"{len(posts)} rascunho(s) criados no calendário editorial com as datas propostas. Escreve o "
                     "texto final de cada um no Criador de conteúdos ou diretamente no calendário.")
            st.rerun()


# --- Desempenho -------------------------------------------------------------------------------------------

def _performance_tab(ctx: AppContext) -> None:
    sv = ctx.services
    perf = sv.linkedin.performance()
    if perf is None:
        _no_data("Para analisar o desempenho preciso das estatísticas exportadas do LinkedIn.")
        return
    m = st.columns(4)
    m[0].metric("Publicações com dados", perf.posts_with_metric, border=True)
    m[1].metric(f"Média de {perf.metric_label}", f"{perf.average:,.0f}".replace(",", " "), border=True)
    m[2].metric("Melhor publicação", f"{perf.best[0].value:,.0f}".replace(",", " "), border=True)
    m[3].metric("Com texto importado", perf.posts_with_text, border=True,
                help="O texto vem do arquivo de dados (Shares.csv); as métricas vêm do ficheiro de estatísticas.")
    posts = sorted(perf.best + perf.worst, key=lambda s: s.value, reverse=True)
    df = pd.DataFrame([{
        "Data": format_date(p.published_on), "Publicação": (p.text or "(sem texto)")[:90],
        perf.metric_label.capitalize(): int(p.value),
        "Taxa de interação (%)": p.engagement_rate if p.engagement_rate is not None else None,
    } for p in posts])
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown(f"**Melhores e piores publicações** ({perf.metric_label})")
        st.dataframe(df, hide_index=True)
    with right:
        days = sv.linkedin.weekday_stats()
        if days:
            st.markdown(f"**Média de {perf.metric_label} por dia da semana**")
            order = [d for d in WEEKDAYS_PT if d in {g.label for g in days}]
            fig = px.bar(pd.DataFrame([{"Dia": g.label, "Média": g.average, "Publicações": g.posts} for g in days]),
                         x="Dia", y="Média", hover_data=["Publicações"], category_orders={"Dia": order})
            fig.update_layout(height=260, margin={"l": 0, "r": 0, "t": 10, "b": 0}, xaxis_title=None, yaxis_title=None)
            st.plotly_chart(fig, config={"displayModeBar": False})
        lengths = sv.linkedin.length_stats()
        if lengths:
            st.markdown("**Comprimento do texto**")
            st.dataframe(pd.DataFrame([{"Comprimento": g.label, "Publicações": g.posts, "Média": round(g.average),
                                        "Face à média (%)": g.vs_overall_pct} for g in lengths]), hide_index=True)
    st.caption("Valores calculados a partir dos ficheiros que importaste. Com poucas publicações, as diferenças podem "
               "ser apenas acaso.")
    if st.button("Analisar com IA", icon=":material/psychology:"):
        ok, result = ui.run_action(ctx, lambda: sv.insights.analyze_performance(ctx.engine),
                                   spinner=ui.ai_spinner_text(ctx, "A analisar o desempenho"))
        if ok:
            st.session_state[ANALYSIS_KEY] = (result.text, asdict(result.origin))
    analysis = st.session_state.get(ANALYSIS_KEY)
    if analysis:
        with st.container(border=True):
            ui.safe_markdown(analysis[0])
            ui.origin_caption(analysis[1])
            ui.feedback_widget(ctx, analysis[1].get("generation_id"), "performance")


# --- Hashtags ---------------------------------------------------------------------------------------------

def _hashtags_tab(ctx: AppContext) -> None:
    sv = ctx.services
    stats = sv.linkedin.hashtag_stats()
    suggestions = sv.linkedin.suggested_hashtags(sv.profile.get(), n=10)
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown("**Desempenho das hashtags que já usaste**")
        if stats:
            st.dataframe(pd.DataFrame([{"Hashtag": g.label, "Publicações": g.posts, "Média": round(g.average),
                                        "Face à média (%)": g.vs_overall_pct} for g in stats]), hide_index=True)
            st.caption("Só entram hashtags usadas em pelo menos 2 publicações com estatísticas.")
        else:
            st.caption("Ainda não há hashtags com dados suficientes (são precisas publicações com texto e "
                       "estatísticas importadas).")
    with right:
        st.markdown("**Sugestões para o teu perfil**")
        if not suggestions:
            st.caption("Completa o perfil (área e competências) para receberes sugestões.")
        for tag, reason in suggestions:
            st.markdown(f"`{tag}` — {reason}")
        if suggestions:
            st.code(" ".join(t for t, _ in suggestions[: ctx.config.max_hashtags]), language=None)
            st.caption(f"Recomendação: até {ctx.config.max_hashtags} hashtags por publicação (configurável em "
                       "Definições → Limites).")


# --- Rede -------------------------------------------------------------------------------------------------

def _network_tab(ctx: AppContext) -> None:
    sv = ctx.services
    profile = sv.profile.get()
    counts = sv.linkedin.counts()
    st.caption("A tua rede vem do ficheiro oficial «Connections.csv» (só ligações de 1.º grau, sem emails). A "
               "aplicação não pesquisa nem contacta ninguém: sugere com quem falar e prepara a mensagem para tu "
               "enviares.")
    if profile is not None:
        links = sv.linkedin.search_links(profile)
        if links:
            st.markdown("**Pesquisas sugeridas** (abrem no LinkedIn, feitas por ti)")
            cols = st.columns(min(len(links), 4))
            for col, (label, url) in zip(cols, links, strict=False):
                col.link_button(label, url, icon=":material/open_in_new:", width="stretch")
    if counts["contacts"] == 0:
        _no_data("Ainda não importaste as tuas ligações.")
        return
    if profile is None:
        st.info("Configura o perfil para ordenar a tua rede pela relevância para os teus objetivos.")
        return
    focus = st.text_input("Foco (opcional)", key="li_focus", placeholder="Ex.: logística, dados, recrutamento",
                          help="Palavras que tornam uma ligação mais relevante para o objetivo de agora.")
    matches = sv.linkedin.rank_contacts(profile, focus=focus, limit=40)
    st.markdown(f"**{len(matches)} ligações relevantes** de {counts['contacts']}")
    if not matches:
        st.caption("Nenhuma ligação corresponde aos cargos, setores ou objetivos do perfil. Ajusta o perfil ou o foco.")
        return
    df = pd.DataFrame([{"id": m.contact.id, "Relevância": m.score, "Nome": m.contact.full_name,
                        "Cargo": m.contact.position or "—", "Empresa": m.contact.company or "—",
                        "Porquê": "; ".join(m.reasons)} for m in matches])
    event = st.dataframe(df, hide_index=True, on_select="rerun", selection_mode="single-row", key="li_network_table",
                         column_config={"id": None, "Relevância": st.column_config.ProgressColumn(
                             "Relevância", min_value=0, max_value=100, format="%d")})
    rows = event.selection.rows if event is not None else []
    if rows:
        chosen = matches[rows[0]]
        with st.container(border=True):
            st.markdown(f"**{ui.escape_markdown(chosen.contact.full_name)}** · "
                        f"{ui.escape_markdown(chosen.contact.position or '—')} · "
                        f"{ui.escape_markdown(chosen.contact.company or '—')}")
            st.caption("Ligação desde " + format_date(chosen.contact.connected_on))
            if st.button("Preparar mensagem (cria o contacto na prospeção)", type="primary", icon=":material/mail:"):
                ok, prospect_id = ui.run_action(ctx, lambda: sv.linkedin.contact_to_prospect(chosen.contact.id))
                if ok:
                    st.session_state["msg_prospect_id"] = prospect_id
                    navigation.go("mensagens")


# --- Importação -----------------------------------------------------------------------------------------

def _import_tab(ctx: AppContext) -> None:
    sv = ctx.services
    counts = sv.linkedin.counts()
    st.markdown(f"Dados importados: **{counts['posts']}** publicações ({counts['posts_with_metrics']} com "
                f"estatísticas) e **{counts['contacts']}** ligações.")
    with st.expander("Como obter os ficheiros oficiais", icon=":material/help:", expanded=counts["posts"] == 0):
        st.markdown(
            "1. **Arquivo de dados (ZIP):** LinkedIn → Eu → Definições e privacidade → Privacidade dos dados → "
            "«Obter uma cópia dos seus dados». Inclui perfil, experiência, competências, publicações e ligações.\n"
            "2. **Estatísticas das publicações (XLSX):** o teu perfil → Análises → Impressões das publicações → "
            "Exportar. Inclui as publicações de topo com impressões e interações.\n"
            "3. **Alternativa:** preenche o modelo CSV com as métricas que vês no LinkedIn.\n\n"
            "O LinkedIn não disponibiliza estas estatísticas por API a aplicações de particulares; por isso a "
            "importação é feita por ficheiro. Os nomes dos menus podem variar."
        )
    own = st.checkbox("São os meus próprios dados, descarregados por mim do LinkedIn.", key="li_own")
    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.markdown("**Arquivo de dados (ZIP)**")
        zip_file = st.file_uploader("ZIP do LinkedIn", type=["zip"], key="li_zip", label_visibility="collapsed")
        if st.button("Importar arquivo", disabled=not (zip_file and own), icon=":material/upload:"):
            ok, export = ui.run_action(ctx, lambda: parse_export_zip(zip_file.getvalue()))
            if ok:
                report = sv.linkedin.import_export(export)
                ui.flash(f"Arquivo importado: {report.connections_added} ligações novas, {report.posts_added} "
                         f"publicações novas ({', '.join(export.files_found)}).")
                for warning in report.warnings:
                    ui.flash(warning, "warning")
                st.rerun()
    with c2, st.container(border=True):
        st.markdown("**Estatísticas das publicações (XLSX ou CSV)**")
        stats_file = st.file_uploader("Estatísticas", type=["xlsx", "csv"], key="li_stats",
                                      label_visibility="collapsed")
        st.download_button("Descarregar modelo CSV", analytics_template_csv(), "modelo_estatisticas_linkedin.csv",
                           mime="text/csv", on_click="ignore", icon=":material/download:")
        if st.button("Importar estatísticas", disabled=not (stats_file and own), icon=":material/upload:"):
            ok, analytics = ui.run_action(ctx, lambda: parse_analytics_file(stats_file.getvalue(), stats_file.name))
            if ok:
                report = sv.linkedin.import_analytics(analytics)
                ui.flash(f"Estatísticas importadas: {report.posts_updated} publicações atualizadas, "
                         f"{report.posts_added} novas.")
                for warning in report.warnings:
                    ui.flash(warning, "warning")
                st.rerun()
    st.divider()
    if st.button("Eliminar os dados importados do LinkedIn", icon=":material/delete:"):
        _confirm_delete(ctx)


@st.dialog("Eliminar dados importados")
def _confirm_delete(ctx: AppContext) -> None:
    st.write("Vais eliminar as publicações, estatísticas e ligações importadas do LinkedIn neste espaço. O perfil, "
             "o calendário e o CRM mantêm-se. Esta ação não pode ser anulada.")
    c1, c2 = st.columns(2)
    if c1.button("Eliminar", type="primary"):
        ok, _ = ui.run_action(ctx, ctx.services.linkedin.delete_imported)
        if ok:
            ui.flash("Dados importados do LinkedIn eliminados.")
            st.rerun()
    if c2.button("Cancelar"):
        st.rerun()


DOWNLOAD_DATA_URL = "https://www.linkedin.com/mypreferences/d/download-my-data"


def _my_linkedin(ctx: AppContext) -> None:
    """Estado dos dados do LinkedIn do próprio utilizador e o que falta para a análise ser sobre ele."""
    counts = ctx.services.linkedin.counts()
    with st.container(border=True):
        head, status = st.columns([3, 2], vertical_alignment="center")
        head.markdown("**O teu LinkedIn**")
        if ctx.linkedin_token is not None:
            status.success("Ligado nesta sessão", icon=":material/link:")
        else:
            status.caption(":material/link_off: Não ligado nesta sessão (necessário só para publicar).")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Publicações", counts["posts"])
        c2.metric("Com estatísticas", counts["posts_with_metrics"])
        c3.metric("Ligações", counts["contacts"])
        c4.metric("Publicadas pela app", counts["app_posts"])
        if counts["posts_with_metrics"] == 0:
            st.markdown(
                "Para a análise, o plano e o agente trabalharem com **o teu** LinkedIn, importa os teus dados:\n"
                f"1. Pede a cópia dos teus dados ao LinkedIn ([abrir a página]({DOWNLOAD_DATA_URL})) — o ficheiro "
                "chega por email, normalmente em minutos (publicações e ligações) ou até 24 horas (arquivo completo).\n"
                "2. Exporta as estatísticas das tuas publicações: o teu perfil → Análises → Impressões das "
                "publicações → Exportar.\n"
                "3. Importa os dois ficheiros no separador **Importar dados**.")
            st.caption("Porquê por ficheiro? O LinkedIn só dá acesso às publicações e estatísticas de um membro por "
                       "API a parceiros aprovados (permissão r_member_social), por isso esta aplicação não as pode "
                       "ler diretamente. As publicações feitas através da aplicação ficam registadas aqui e as "
                       "estatísticas juntam-se quando importares a exportação.")
        elif counts["app_posts"]:
            st.caption("As publicações feitas pela aplicação recebem estatísticas quando voltares a importar a "
                       "exportação do LinkedIn.")


def render() -> None:
    ctx = require_context()
    ui.page_header("Análise LinkedIn", "Plano de publicações, desempenho, hashtags e rede, com base no teu perfil e "
                                       "nos ficheiros oficiais que exportas do LinkedIn.")
    ui.require_profile(ctx)
    if ctx.is_demo_workspace:
        st.info("Espaço de demonstração: as publicações, estatísticas e ligações são fictícias.", icon=":material/science:")
    else:
        _my_linkedin(ctx)
    tabs = st.tabs(["Plano de publicações", "Desempenho", "Hashtags", "Rede", "Importar dados"], key="li_tabs")
    with tabs[0]:
        _plan_tab(ctx)
    with tabs[1]:
        _performance_tab(ctx)
    with tabs[2]:
        _hashtags_tab(ctx)
    with tabs[3]:
        _network_tab(ctx)
    with tabs[4]:
        _import_tab(ctx)
