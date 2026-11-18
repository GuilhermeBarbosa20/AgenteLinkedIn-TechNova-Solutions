"""Página: Prospeção B2B (importação CSV, Lead Scoring e lista de potenciais clientes)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from growth_agent.config import PROJECT_ROOT
from growth_agent.constants import (
    COMPANY_SIZE_LABELS,
    COMPANY_SIZE_ORDER,
    SCORING_CRITERIA,
    STAGE_LABELS,
    OpportunityStage,
)
from growth_agent.services import scoring
from growth_agent.services.csv_import import ImportPreview, build_template_csv
from growth_agent.ui import components as ui
from growth_agent.ui import navigation
from growth_agent.ui.context import AppContext, require_context
from growth_agent.utils.dates import format_datetime
from growth_agent.utils.text import format_decimal

SELECTED_KEY = "pros_selected"
UPLOAD_COUNTER = "pros_upload_counter"
DEMO_FILES = {
    "potenciais_clientes_demo.csv": "Lista de demonstração (8 empresas válidas)",
    "potenciais_clientes_com_erros.csv": "Ficheiro com erros (para demonstrar a validação)",
}
QUAL_COLORS = {"Prioritário": "green", "Qualificado": "blue", "Não qualificado": "gray", "Sem pontuação": "gray"}
STATUS_COLORS = {scoring.MATCH: "green", scoring.PARTIAL: "orange", scoring.NO_MATCH: "red", scoring.MISSING: "gray"}


def _demo_dir() -> Path:
    return PROJECT_ROOT / "data" / "demo"


# --- Lista ---------------------------------------------------------------------------------------

def _list_tab(ctx: AppContext) -> None:
    sv = ctx.services
    if sv.profile.get() is None:
        st.info("Configura o perfil empresarial para calcular as pontuações.", icon=":material/info:")
    c1, c2, c3, c4 = st.columns([3, 3, 3, 2])
    search = c1.text_input("Pesquisar", key="pros_search", placeholder="Empresa, contacto ou necessidade")
    sectors = ui.multiselect(c2, "Setor", sv.prospects.sectors(), key="pros_sectors")
    sizes = ui.multiselect(c3, "Dimensão", [s.value for s in COMPANY_SIZE_ORDER], key="pros_sizes",
                           format_func=lambda v: COMPANY_SIZE_LABELS[v])
    min_score = c4.number_input("Pontuação mínima", 0, 100, 0, step=10, key="pros_min")
    only_qualified = st.toggle("Mostrar apenas qualificados", key="pros_only_q")
    rows = sv.prospects.rows(sectors=sectors or None, sizes=sizes or None, min_score=int(min_score), search=search,
                             only_qualified=only_qualified)
    total = sv.prospects.count()
    if total == 0:
        ui.empty_state("Ainda não há potenciais clientes",
                       "Importa uma lista em CSV no separador «Importar CSV» ou adiciona uma empresa manualmente.",
                       icon=":material/travel_explore:")
        return

    a1, a2, a3 = st.columns([3, 2, 2], vertical_alignment="center")
    a1.caption(f"{len(rows)} de {total} potenciais clientes · clica numa linha para ver o detalhe da pontuação.")
    if a2.button("Recalcular pontuações", icon=":material/calculate:", width="stretch"):
        ok, n = ui.run_action(ctx, sv.prospects.rescore_all)
        if ok:
            ui.flash(f"Pontuações recalculadas para {n} potenciais clientes.")
            st.rerun()
    a3.download_button("Exportar lista (CSV)", data=sv.prospects.export_csv(rows),
                       file_name="potenciais_clientes_analisados.csv", mime="text/csv", icon=":material/download:",
                       width="stretch", on_click="ignore", disabled=not rows)

    df = pd.DataFrame([{
        "id": r.id, "Empresa": r.company_name, "Pontuação": r.score if r.score is not None else None,
        "Qualificação": r.qualification, "Completude": r.completeness, "Setor": r.sector or "—",
        "Localização": r.location or "—", "Dimensão": r.size_label, "Contacto": r.contact_name or "—",
        "Cargo": r.contact_role or "—", "CRM": STAGE_LABELS.get(r.opportunity_stage or "", "—"),
    } for r in rows])
    ids = [r.id for r in rows]

    def on_select() -> None:
        state = st.session_state.get("pros_table")
        selected = state.selection.rows if state is not None else []
        if selected:
            st.session_state[SELECTED_KEY] = ids[selected[0]]

    if rows:
        st.dataframe(
            df, hide_index=True, on_select=on_select, selection_mode="single-row", key="pros_table",
            column_config={
                "id": None,
                "Pontuação": st.column_config.ProgressColumn("Pontuação", min_value=0, max_value=100, format="%d"),
                "Completude": st.column_config.NumberColumn("Completude", format="%d%%"),
            },
        )
    selected = st.session_state.get(SELECTED_KEY)
    if selected and selected in ids:
        _detail(ctx, selected)


def _detail(ctx: AppContext, prospect_id: int) -> None:
    sv = ctx.services
    prospect = sv.prospects.get(prospect_id)
    score = sv.prospects.latest_score(prospect_id)
    qualified, priority = sv.settings.thresholds()
    with st.container(border=True):
        head, close = st.columns([6, 1])
        head.markdown(f"### {prospect.company_name}")
        if close.button("Fechar", key="pros_close"):
            st.session_state.pop(SELECTED_KEY, None)
            st.rerun()
        if score:
            label = scoring.qualification_label(score.total, qualified, priority)
            m1, m2, m3 = st.columns(3)
            m1.metric("Pontuação (0–100)", score.total, border=True)
            m2.metric("Completude dos dados", f"{score.completeness}%", border=True)
            m3.metric("Qualificação", label, border=True)
        left, right = st.columns([2, 3], gap="large")
        with left:
            st.markdown("**Dados do potencial cliente**")
            facts = {
                "Setor": prospect.sector, "Localização": prospect.location,
                "Dimensão": COMPANY_SIZE_LABELS.get(prospect.size_category or "", prospect.size_raw),
                "Website": prospect.website, "Contacto": prospect.contact_name, "Cargo": prospect.contact_role,
                "Descrição": prospect.description, "Necessidades": prospect.needs, "Notas": prospect.notes,
            }
            for label_text, value in facts.items():
                ui.field(label_text, value)
            st.caption(f"Origem: {prospect.source} · criado em {format_datetime(prospect.created_at)}")
        with right:
            st.markdown("**Como foi calculada a pontuação**")
            if score is None:
                st.caption("Sem pontuação: configura o perfil e recalcula.")
            else:
                for c in score.breakdown:
                    with st.container(border=True):
                        a, b = st.columns([3, 2])
                        points = int(c["points"]) if float(c["points"]).is_integer() else c["points"]
                        a.markdown(f"**{c['label']}** — {points}/{c['weight']}")
                        with b:
                            ui.badge(scoring.STATUS_LABELS[c["status"]], STATUS_COLORS[c["status"]])
                        st.caption(c["detail"])
                st.caption(f"Pesos usados: {', '.join(f'{SCORING_CRITERIA.get(k, k)} {v}' for k, v in score.weights.items())} · "
                           f"calculado em {format_datetime(score.created_at)}. A pontuação é determinística: "
                           "a IA não a calcula nem a altera.")
                if st.button("Explicar com IA", icon=":material/psychology:", key="pros_explain"):
                    ok, result = ui.run_action(ctx, lambda: sv.prospects.explain_with_ai(ctx.engine, prospect_id),
                                               spinner=ui.ai_spinner_text(ctx, "A preparar a explicação"))
                    if ok:
                        st.session_state[f"pros_ai_{prospect_id}"] = (result.text, result.origin)
                explained = st.session_state.get(f"pros_ai_{prospect_id}")
                if explained:
                    with st.container(border=True):
                        ui.safe_markdown(explained[0])
                        ui.origin_caption(explained[1])
                missing = [c["label"].lower() for c in score.breakdown if c["status"] == scoring.MISSING]
                if missing:
                    st.info("Para uma pontuação mais fiável, confirma: " + ", ".join(missing) + ".",
                            icon=":material/help:")

        st.divider()
        active = sv.crm.active_for_prospect(prospect_id)
        actions = st.container(horizontal=True)
        if active:
            actions.success(f"No CRM: {STAGE_LABELS[active.stage]}", icon=":material/check:", width="content")
        elif actions.button("Criar oportunidade no CRM", type="primary", icon=":material/add_task:"):
            stage = OpportunityStage.QUALIFIED if score and score.total >= qualified else OpportunityStage.IDENTIFIED
            ok, _ = ui.run_action(ctx, lambda: sv.crm.create(prospect_id, stage=stage))
            if ok:
                ui.flash(f"Oportunidade criada no CRM na fase «{STAGE_LABELS[stage]}».")
                st.rerun()
        if actions.button("Preparar mensagem", icon=":material/mail:"):
            st.session_state["msg_prospect_id"] = prospect_id
            navigation.go("mensagens")
        with actions.popover("Editar dados", icon=":material/edit:"):
            _edit_form(ctx, prospect)
        if actions.button("Eliminar", icon=":material/delete:", key="pros_delete"):
            _confirm_delete(ctx, prospect_id, prospect.company_name)


def _prospect_fields(prefix: str, defaults: dict | None = None) -> dict:
    d = defaults or {}
    c1, c2 = st.columns(2)
    data = {
        "company_name": c1.text_input("Nome da empresa *", value=d.get("company_name", ""), key=f"{prefix}_name",
                                      max_chars=150),
        "sector": c2.text_input("Setor", value=d.get("sector", ""), key=f"{prefix}_sector", max_chars=120),
    }
    c1, c2, c3 = st.columns(3)
    data["location"] = c1.text_input("Localização", value=d.get("location", ""), key=f"{prefix}_loc", max_chars=120,
                                     help="Ex.: Aveiro ou Porto, Portugal")
    data["size_raw"] = c2.text_input("Dimensão", value=d.get("size_raw", ""), key=f"{prefix}_size", max_chars=60,
                                     help="N.º de colaboradores (ex.: 45) ou escalão (Micro, Pequena, Média, Grande)")
    data["website"] = c3.text_input("Website", value=d.get("website", ""), key=f"{prefix}_web", max_chars=200)
    c1, c2 = st.columns(2)
    data["contact_name"] = c1.text_input("Nome do contacto", value=d.get("contact_name", ""), key=f"{prefix}_contact",
                                         max_chars=120)
    data["contact_role"] = c2.text_input("Cargo", value=d.get("contact_role", ""), key=f"{prefix}_role", max_chars=120)
    data["description"] = st.text_area("Descrição da empresa", value=d.get("description", ""), key=f"{prefix}_desc",
                                       max_chars=1500)
    data["needs"] = st.text_area("Necessidades identificadas", value=d.get("needs", ""), key=f"{prefix}_needs",
                                 max_chars=1500)
    data["notes"] = st.text_area("Notas comerciais", value=d.get("notes", ""), key=f"{prefix}_notes", max_chars=1500)
    return data


def _edit_form(ctx: AppContext, prospect) -> None:  # noqa: ANN001
    with st.form(f"pros_edit_{prospect.id}"):
        data = _prospect_fields(f"pe{prospect.id}", {
            "company_name": prospect.company_name, "sector": prospect.sector, "location": prospect.location,
            "size_raw": prospect.size_raw, "website": prospect.website, "contact_name": prospect.contact_name,
            "contact_role": prospect.contact_role, "description": prospect.description, "needs": prospect.needs,
            "notes": prospect.notes,
        })
        if st.form_submit_button("Guardar e recalcular", type="primary"):
            ok, _ = ui.run_action(ctx, lambda: ctx.services.prospects.update(prospect.id, data))
            if ok:
                ui.flash("Dados atualizados e pontuação recalculada.")
                st.rerun()


@st.dialog("Eliminar potencial cliente")
def _confirm_delete(ctx: AppContext, prospect_id: int, name: str) -> None:
    st.write(f"Vais eliminar «{name}» e, com ele, as pontuações, oportunidades, mensagens e interações associadas. "
             "Esta ação não pode ser anulada.")
    c1, c2 = st.columns(2)
    if c1.button("Eliminar definitivamente", type="primary"):
        ok, _ = ui.run_action(ctx, lambda: ctx.services.prospects.delete(prospect_id))
        if ok:
            st.session_state.pop(SELECTED_KEY, None)
            ui.flash(f"«{name}» foi eliminado.")
            st.rerun()
    if c2.button("Cancelar"):
        st.rerun()


# --- Importação ----------------------------------------------------------------------------------------

def _show_preview(ctx: AppContext, preview: ImportPreview, filename: str) -> None:
    sv = ctx.services
    m = st.columns(4)
    m[0].metric("Linhas com dados", preview.total_rows, border=True)
    m[1].metric("Válidas para importar", len(preview.valid), border=True)
    m[2].metric("Com erros", len(preview.errors), border=True)
    m[3].metric("Duplicadas", len(preview.duplicates), border=True)
    st.caption(f"Codificação detetada: {preview.encoding} · separador: «{preview.delimiter}» · "
               f"linhas vazias ignoradas: {preview.empty_rows}")
    with st.expander("Colunas reconhecidas", icon=":material/view_column:"):
        st.dataframe(pd.DataFrame([{"Coluna no ficheiro": original, "Campo": field}
                                   for field, original in preview.mapped_columns.items()]), hide_index=True)
        if preview.ignored_columns:
            st.caption("Colunas ignoradas (não reconhecidas): " + ", ".join(preview.ignored_columns))
    if preview.sensitive_columns:
        st.warning("Por privacidade, estas colunas com dados pessoais desnecessários foram ignoradas e não serão "
                   "guardadas: " + ", ".join(preview.sensitive_columns), icon=":material/shield:")
    if preview.errors:
        st.markdown("**Linhas com erros** (não serão importadas)")
        st.dataframe(pd.DataFrame([{"Linha": e.line, "Empresa": e.company, "Problema": e.message}
                                   for e in preview.errors]), hide_index=True)
    if preview.duplicates:
        st.markdown("**Duplicados** (não serão importados)")
        st.dataframe(pd.DataFrame([{"Linha": d.line, "Empresa": d.company, "Motivo": d.message}
                                   for d in preview.duplicates]), hide_index=True)
    if preview.valid:
        st.markdown("**Linhas válidas**")
        st.dataframe(pd.DataFrame([{"Linha": line, "Empresa": p.company_name, "Setor": p.sector,
                                    "Localização": p.location, "Dimensão": p.size_raw, "Cargo": p.contact_role}
                                   for line, p in preview.valid]), hide_index=True)
        if st.button(f"Importar {len(preview.valid)} potenciais clientes", type="primary", icon=":material/upload:"):
            ok, summary = ui.run_action(ctx, lambda: sv.prospects.commit_import(preview, filename),
                                        spinner="A importar e a calcular pontuações…")
            if ok:
                st.session_state[UPLOAD_COUNTER] = st.session_state.get(UPLOAD_COUNTER, 0) + 1
                st.session_state.pop("pros_demo_file", None)
                ui.flash(f"Importação concluída: {summary.imported} importados, {summary.rejected} com erros, "
                         f"{summary.duplicated} duplicados. As pontuações já foram calculadas.")
                st.rerun()
    else:
        st.error("Não há linhas válidas para importar. Corrige o ficheiro e volta a carregá-lo.", icon=":material/error:")


def _import_tab(ctx: AppContext) -> None:
    sv = ctx.services
    cfg = ctx.config
    st.markdown("Importa uma lista de potenciais clientes que tenhas **legitimamente**: dados introduzidos por ti, "
                "fontes autorizadas ou ficheiros fictícios. A aplicação não recolhe dados do LinkedIn.")
    c1, c2 = st.columns([3, 2], vertical_alignment="center")
    c1.caption("Cabeçalhos aceites: empresa (obrigatório), setor, localização, dimensão, website, contacto, cargo, "
               "descrição, necessidades, notas. Separador «;» ou «,»; UTF-8 ou Windows-1252. Limites: "
               f"{format_decimal(cfg.csv_max_bytes / 1_000_000)} MB e {cfg.csv_max_rows} linhas.")
    c2.download_button("Descarregar modelo CSV", data=build_template_csv(), file_name="modelo_potenciais_clientes.csv",
                       mime="text/csv", icon=":material/download:", on_click="ignore", width="stretch")
    legit = st.checkbox("Confirmo que tenho base legítima para tratar estes dados e que não foram recolhidos do "
                        "LinkedIn sem autorização.", key="pros_legit")
    counter = st.session_state.get(UPLOAD_COUNTER, 0)
    uploaded = st.file_uploader("Ficheiro CSV", type=["csv"], key=f"pros_upload_{counter}", disabled=not legit)

    if ctx.is_demo_workspace:
        st.caption("Ficheiros de demonstração (fictícios):")
        cols = st.columns(len(DEMO_FILES))
        for col, (name, label) in zip(cols, DEMO_FILES.items(), strict=True):
            if col.button(label, key=f"pros_demo_{name}", disabled=not legit, icon=":material/description:",
                          width="stretch"):
                st.session_state["pros_demo_file"] = name

    data: bytes | None = None
    filename = ""
    if uploaded is not None:
        data, filename = uploaded.getvalue(), uploaded.name
        st.session_state.pop("pros_demo_file", None)
    elif st.session_state.get("pros_demo_file"):
        filename = st.session_state["pros_demo_file"]
        path = _demo_dir() / filename
        try:
            data = path.read_bytes()
        except OSError:
            st.error(f"Não foi possível abrir o ficheiro de demonstração {filename}.")
    if not legit:
        st.caption("Confirma a base legítima para ativar a importação.")
        return
    if data is None:
        return
    st.markdown(f"#### Pré-visualização de «{filename}»")
    ok, preview = ui.run_action(ctx, lambda: sv.prospects.preview_import(data, max_bytes=cfg.csv_max_bytes,
                                                                          max_rows=cfg.csv_max_rows))
    if ok:
        _show_preview(ctx, preview, filename)

    batches = sv.prospects.import_batches()
    if batches:
        with st.expander("Histórico de importações", icon=":material/history:"):
            st.dataframe(pd.DataFrame([{
                "Data": format_datetime(b.created_at), "Ficheiro": b.filename, "Importados": b.rows_imported,
                "Com erros": b.rows_rejected, "Duplicados": b.rows_duplicated, "Codificação": b.encoding,
            } for b in batches]), hide_index=True)


def _manual_tab(ctx: AppContext) -> None:
    with st.form("pros_new", clear_on_submit=True):
        data = _prospect_fields("pn")
        if st.form_submit_button("Adicionar potencial cliente", type="primary", icon=":material/add:"):
            ok, prospect = ui.run_action(ctx, lambda: ctx.services.prospects.create(data))
            if ok:
                st.session_state[SELECTED_KEY] = prospect.id
                ui.flash(f"«{prospect.company_name}» adicionado e pontuado.")
                st.rerun()


def render() -> None:
    ctx = require_context()
    ui.page_header("Prospeção B2B", "Importa, qualifica e prioriza potenciais clientes com um Lead Scoring explicável "
                                    "(0–100), calculado por regras e não pela IA.")
    tab_list, tab_import, tab_manual = st.tabs(["Potenciais clientes", "Importar CSV", "Adicionar manualmente"],
                                               key="pros_tabs")
    with tab_list:
        _list_tab(ctx)
    with tab_import:
        _import_tab(ctx)
    with tab_manual:
        _manual_tab(ctx)
