"""Página: Definições (IA, dados, Lead Scoring, limites, qualidade da IA e privacidade)."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from pydantic import ValidationError

from growth_agent.ai.base import AIError
from growth_agent.ai.claude_provider import CLAUDE_MODELS, EFFORT_LEVELS, api_key_configured
from growth_agent.ai.factory import build_provider
from growth_agent.config import RECOMMENDED_MODELS
from growth_agent.constants import AI_MODE_LABELS, SCORING_CRITERIA, WORKSPACE_LABELS, AIMode, Workspace
from growth_agent.linkedin.oauth import LinkedInOAuth
from growth_agent.services import data_management
from growth_agent.ui import components as ui
from growth_agent.ui.context import (
    AppContext,
    clear_linkedin_session,
    clear_provider_status,
    close_user_databases,
    end_session,
    provider_status,
    require_context,
    users_dir,
)
from growth_agent.ui.pages import auth
from growth_agent.utils.dates import format_datetime, utcnow
from growth_agent.workspace import reset_demo

PRIVACY_NOTICE = """
**Aviso de privacidade do protótipo**

- A aplicação funciona apenas neste computador e aceita ligações apenas de `localhost`. Cada conta tem os seus
  próprios ficheiros de dados; as palavras-passe são guardadas com hash (scrypt), nunca em texto.
- A sessão termina quando recarregas a página ou fechas o separador (é preciso entrar de novo).
- Os dados ficam em ficheiros SQLite locais. A demonstração e os teus dados estão em ficheiros separados.
- Se ligares o LinkedIn, o token de acesso fica apenas na memória da sessão (não é gravado em disco). A aplicação só
  publica no teu perfil quando o pedes, depois de aprovares o texto.
- A IA local (Ollama) corre neste computador: os dados não são enviados para serviços externos. No modo de
  demonstração não há IA: as respostas são predefinidas.
- **Exceção opcional — Claude:** se escolheres o modo Claude, os dados usados em cada pedido (perfil, publicações,
  potenciais clientes, conversa com o agente) são enviados à Anthropic e cada pedido é pago na tua conta. A chave fica
  apenas no ficheiro `.env`.
- A aplicação não recolhe perfis de outras pessoas, não pesquisa no LinkedIn e não envia mensagens nem pedidos de
  ligação. Os dados do LinkedIn vêm dos ficheiros que tu exportas (os emails das ligações são ignorados).
- Na importação, colunas com dados pessoais desnecessários (email, telefone, etc.) são ignoradas.
- Podes exportar e eliminar todos os dados nesta página.
- Estas medidas técnicas **não tornam, por si só, o tratamento conforme ao RGPD**: a base legal, a informação aos
  titulares e a retenção dos dados são responsabilidade de quem utiliza a aplicação.
"""


def _settings_error(exc: ValidationError) -> None:
    for error in exc.errors():
        ctx_error = (error.get("ctx") or {}).get("error")
        st.error(str(ctx_error) if ctx_error else f"Valor inválido em «{error['loc'][0]}».", icon=":material/error:")


def _claude_section(ctx: AppContext) -> None:
    cfg = ctx.config
    with st.expander("Claude (API da Anthropic) — opcional e pago", icon=":material/psychology:",
                     expanded=cfg.ai_mode == AIMode.CLAUDE):
        st.warning("Com o Claude, cada pedido **é pago** na tua conta da Anthropic, precisa de Internet e **envia à "
                   "Anthropic** os dados usados no pedido (perfil, publicações, potenciais clientes e conversa com o "
                   "agente). Os outros modos não enviam nada para fora deste computador.", icon=":material/payments:")
        if api_key_configured():
            st.caption("Chave da API encontrada no ficheiro .env (não é mostrada nem guardada noutro sítio).")
        else:
            st.markdown("1. Cria uma chave em **console.anthropic.com → API Keys** (a conta precisa de crédito).\n"
                        "2. Acrescenta ao ficheiro `.env` na pasta do projeto: `ANTHROPIC_API_KEY=<a tua chave>`\n"
                        "3. Reinicia a aplicação e escolhe «Claude» acima.")
        with st.form("set_claude"):
            models = list(dict.fromkeys([cfg.claude_model, *CLAUDE_MODELS]))
            c1, c2 = st.columns(2)
            model = c1.selectbox("Modelo", models, index=0, format_func=lambda m: CLAUDE_MODELS.get(m, m))
            effort = c2.segmented_control("Esforço de raciocínio", list(EFFORT_LEVELS), default=cfg.claude_effort,
                                          format_func={"low": "Baixo", "medium": "Médio", "high": "Alto"}.get,
                                          help="Mais esforço: respostas mais cuidadas, mais lentas e mais caras.")
            if st.form_submit_button("Guardar Claude", icon=":material/save:"):
                try:
                    ctx.store.update(claude_model=model, claude_effort=effort or cfg.claude_effort)
                except ValidationError as exc:
                    _settings_error(exc)
                else:
                    clear_provider_status()
                    ui.flash("Configuração do Claude guardada.")
                    st.rerun()
        if st.button("Testar Claude", icon=":material/network_check:", key="test_claude",
                     help="Confirma a chave e o modelo sem gerar texto (não tem custo)."):
            clear_provider_status()
            result = build_provider(cfg.model_copy(update={"ai_mode": AIMode.CLAUDE})).status()
            (st.success if result.available else st.error)(result.message)


def _ai_tab(ctx: AppContext) -> None:
    cfg = ctx.config
    modes = list(AIMode)
    mode = st.radio("Modo de IA", modes, index=modes.index(cfg.ai_mode), format_func=lambda v: AI_MODE_LABELS[v],
                    horizontal=True, key="set_mode",
                    captions=["Gratuito, neste computador, sem Internet.",
                              "Mais capaz; pago por utilização, com Internet; os dados vão para a Anthropic.",
                              "Sem IA: respostas predefinidas, sempre identificadas como tal."])
    if mode != cfg.ai_mode:
        ctx.store.update(ai_mode=mode)
        clear_provider_status()
        ui.flash(f"Modo alterado para «{AI_MODE_LABELS[mode]}».")
        st.rerun()

    status = provider_status(cfg) if cfg.ai_mode != AIMode.DEMO else None
    if status is not None:
        (st.success if status.available else st.error)(status.message)

    _claude_section(ctx)
    st.divider()
    with st.form("set_ai"):
        st.markdown("**Ligação ao Ollama**")
        c1, c2 = st.columns(2)
        url = c1.text_input("Endereço do Ollama", value=cfg.ollama_url,
                            help="Só são aceites endereços locais, para que os dados não saiam deste computador.")
        installed = list(status.installed_models) if status else []
        options = list(dict.fromkeys([cfg.ollama_model, *RECOMMENDED_MODELS, *installed]))
        model = c2.selectbox("Modelo", options, index=0, accept_new_options=True,
                             help="Escolhe um modelo instalado ou escreve o nome de outro.")
        c1, c2, c3 = st.columns(3)
        timeout = c1.number_input("Tempo limite (s)", 10, 900, cfg.ollama_timeout_s, step=10)
        num_ctx = c2.number_input("Contexto (tokens)", 2048, 131072, cfg.ollama_num_ctx, step=1024)
        max_tokens = c3.number_input("Máx. tokens de resposta", 128, 8192, cfg.max_output_tokens, step=128)
        if st.form_submit_button("Guardar ligação", type="primary", icon=":material/save:"):
            try:
                ctx.store.update(ollama_url=url, ollama_model=model or cfg.ollama_model, ollama_timeout_s=int(timeout),
                                 ollama_num_ctx=int(num_ctx), max_output_tokens=int(max_tokens))
            except ValidationError as exc:
                _settings_error(exc)
            else:
                clear_provider_status()
                ui.flash("Ligação ao Ollama guardada.")
                st.rerun()

    c1, c2 = st.columns(2)
    if c1.button("Testar ligação", icon=":material/network_check:", width="stretch"):
        clear_provider_status()
        test_cfg = cfg.model_copy(update={"ai_mode": AIMode.LOCAL})
        result = build_provider(test_cfg).status()
        (st.success if result.available else st.error)(result.message)
        if result.installed_models:
            st.caption("Modelos instalados: " + ", ".join(result.installed_models))
    if c2.button("Pré-carregar o modelo", icon=":material/rocket_launch:", width="stretch",
                 help="Carrega o modelo em memória antes da demonstração, para a primeira resposta ser mais rápida."):
        provider = build_provider(cfg.model_copy(update={"ai_mode": AIMode.LOCAL}))
        try:
            with st.spinner("A carregar o modelo…", show_time=True):
                provider.warm_up()
            st.success("Modelo carregado em memória.")
        except AIError as exc:
            st.error(exc.user_message)

    with st.expander("Como instalar a IA local (gratuito)", icon=":material/help:"):
        st.markdown(
            "1. Instala o Ollama a partir do site oficial (ollama.com) — é gratuito e funciona sem conta.\n"
            "2. Num terminal, descarrega o modelo recomendado:\n\n"
            "```\nollama pull qwen2.5:7b\n```\n"
            "3. Volta aqui, escolhe «IA local (Ollama)» e carrega em «Testar ligação».\n\n"
            "Modelos sugeridos:\n" + "\n".join(f"- `{name}` — {desc}" for name, desc in RECOMMENDED_MODELS.items())
            + "\n\nConfirma sempre a licença do modelo antes de uma utilização comercial."
        )


def _data_tab(ctx: AppContext) -> None:
    workspaces = list(Workspace)
    st.markdown("**Espaço de dados ativo**")
    choice = st.radio("Espaço", workspaces, index=workspaces.index(ctx.workspace),
                      format_func=lambda v: WORKSPACE_LABELS[v], horizontal=True, label_visibility="collapsed",
                      key="set_workspace")
    st.caption("A demonstração e os teus dados ficam em ficheiros separados; mudar de espaço não apaga nada.")
    if choice != ctx.workspace:
        ctx.accounts.set_workspace(ctx.user.id, choice)
        ui.reset_page_state()
        ui.flash(f"Espaço alterado para «{WORKSPACE_LABELS[choice]}».")
        st.rerun()

    st.divider()
    st.markdown("**Exportar dados do espaço ativo**")
    c1, c2, _ = st.columns([2, 2, 3])
    stamp = utcnow().strftime("%Y%m%d-%H%M")
    if c1.button("Preparar exportação", icon=":material/inventory:"):
        st.session_state["set_export"] = (
            data_management.export_json(ctx.db, WORKSPACE_LABELS[ctx.workspace]),
            data_management.export_csv_zip(ctx.db),
        )
    export = st.session_state.get("set_export")
    if export:
        c1.download_button("Descarregar JSON", export[0], file_name=f"growth-agent-{ctx.workspace.value}-{stamp}.json",
                           mime="application/json", icon=":material/download:", on_click="ignore")
        c2.download_button("Descarregar CSV (ZIP)", export[1], file_name=f"growth-agent-{ctx.workspace.value}-{stamp}.zip",
                           mime="application/zip", icon=":material/download:", on_click="ignore")

    st.divider()
    st.markdown("**Repor e eliminar**")
    c1, c2 = st.columns(2)
    if c1.button("Repor dados de demonstração", icon=":material/restart_alt:", disabled=not ctx.is_demo_workspace,
                 help="Disponível no espaço de demonstração. Não afeta os teus dados."):
        _confirm_reset(ctx)
    if c2.button("Eliminar todos os dados deste espaço", icon=":material/delete_forever:"):
        _confirm_delete_all(ctx)


@st.dialog("Repor dados de demonstração")
def _confirm_reset(ctx: AppContext) -> None:
    st.write("Todos os dados do espaço de demonstração voltam ao estado inicial (as alterações feitas na demonstração "
             "perdem-se). Os teus dados reais não são afetados.")
    c1, c2 = st.columns(2)
    if c1.button("Repor agora", type="primary"):
        ok, _ = ui.run_action(ctx, lambda: reset_demo(ctx.db), spinner="A repor os dados de demonstração…")
        if ok:
            ui.reset_page_state()
            ui.flash("Dados de demonstração repostos.")
            st.rerun()
    if c2.button("Cancelar"):
        st.rerun()


@st.dialog("Eliminar todos os dados")
def _confirm_delete_all(ctx: AppContext) -> None:
    label = WORKSPACE_LABELS[ctx.workspace]
    st.error(f"Vais eliminar permanentemente todos os dados do espaço «{label}»: perfil, estratégias, publicações, "
             "potenciais clientes, mensagens, oportunidades e conversas. Esta ação não pode ser anulada. "
             "Exporta primeiro os dados se precisares de uma cópia.")
    typed = st.text_input("Para confirmar, escreve ELIMINAR")
    c1, c2 = st.columns(2)
    if c1.button("Eliminar definitivamente", type="primary", disabled=typed.strip() != "ELIMINAR"):
        ok, counts = ui.run_action(ctx, lambda: data_management.delete_all(ctx.db))
        if ok:
            ui.reset_page_state()
            ui.flash(f"Foram eliminados {sum(counts.values())} registos.")
            st.rerun()
    if c2.button("Cancelar"):
        st.rerun()


def _scoring_tab(ctx: AppContext) -> None:
    sv = ctx.services
    weights = sv.settings.weights()
    qualified, priority = sv.settings.thresholds()
    st.caption("Os pesos definem quanto vale cada critério (soma obrigatória de 100). Ao guardar, todas as pontuações "
               "são recalculadas; o histórico guarda os pesos usados em cada cálculo.")
    with st.form("set_scoring"):
        cols = st.columns(len(SCORING_CRITERIA))
        new_weights = {key: int(col.number_input(label, 0, 100, weights[key], step=5, key=f"set_w_{key}"))
                       for col, (key, label) in zip(cols, SCORING_CRITERIA.items(), strict=True)}
        c1, c2 = st.columns(2)
        new_q = c1.number_input("Limiar «Qualificado»", 0, 100, qualified, step=5)
        new_p = c2.number_input("Limiar «Prioritário»", 0, 100, priority, step=5)
        if st.form_submit_button("Guardar e recalcular", type="primary", icon=":material/calculate:"):
            def save() -> int:
                sv.settings.set_weights(new_weights)
                sv.settings.set_thresholds(int(new_q), int(new_p))
                return sv.prospects.rescore_all() if sv.profile.get() else 0
            ok, n = ui.run_action(ctx, save)
            if ok:
                ui.flash(f"Configuração do Lead Scoring guardada. {n} pontuações recalculadas.")
                st.rerun()
    total = sum(st.session_state.get(f"set_w_{k}", weights[k]) for k in SCORING_CRITERIA)
    st.caption(f"Soma atual dos pesos: {total}")
    with st.expander("Como funciona cada critério", icon=":material/menu_book:"):
        st.markdown(
            "- **Setor**: compatível se o setor do potencial cliente coincidir com um setor-alvo.\n"
            "- **Dimensão**: compatível se o escalão coincidir; 50% se for adjacente a um escalão-alvo.\n"
            "- **Localização**: compatível se pertencer a uma região-alvo (por distrito, de forma simplificada).\n"
            "- **Cargo**: compatível se corresponder a um cargo decisor; 50% se for um cargo de direção.\n"
            "- **Necessidades**: termos em comum com os problemas dos clientes e os serviços do perfil "
            "(2 ou mais = 100%, 1 = 50%).\n"
            "- Dados em falta valem 0 e aparecem como «Sem informação», sem nunca serem estimados."
        )


def _limits_tab(ctx: AppContext) -> None:
    cfg = ctx.config
    with st.form("set_limits"):
        c1, c2, c3 = st.columns(3)
        post_limit = c1.number_input("Limite de caracteres por publicação", 200, 10000, cfg.post_char_limit, step=100,
                                     help="Valor por defeito: 3000. Confirma o limite atual na ajuda oficial do LinkedIn.")
        hashtags = c2.number_input("Máximo de hashtags", 0, 10, cfg.max_hashtags)
        msg_limit = c3.number_input("Limite de caracteres por mensagem", 100, 8000, cfg.message_char_limit, step=100,
                                    help="Valor interno para mensagens curtas, não é um limite oficial do LinkedIn.")
        c1, c2, c3 = st.columns(3)
        csv_mb = c1.number_input("Tamanho máximo do CSV (MB)", 0.1, 5.0, cfg.csv_max_bytes / 1_000_000, step=0.5)
        csv_rows = c2.number_input("Máximo de linhas por CSV", 10, 10000, cfg.csv_max_rows, step=100)
        field_chars = c3.number_input("Máx. caracteres por campo enviado à IA", 200, 20000, cfg.max_field_chars, step=500)
        if st.form_submit_button("Guardar limites", type="primary", icon=":material/save:"):
            try:
                ctx.store.update(post_char_limit=int(post_limit), max_hashtags=int(hashtags),
                                 message_char_limit=int(msg_limit), csv_max_bytes=int(csv_mb * 1_000_000),
                                 csv_max_rows=int(csv_rows), max_field_chars=int(field_chars))
            except ValidationError as exc:
                _settings_error(exc)
            else:
                ui.flash("Limites guardados.")
                st.rerun()


def _quality_tab(ctx: AppContext) -> None:
    summary = ctx.services.generations.quality_summary()
    st.caption("Calculado a partir das chamadas à IA registadas neste espaço e das tuas avaliações (👍/👎). "
               "Não inclui o conteúdo dos pedidos.")
    if not summary:
        ui.empty_state("Ainda não há dados de qualidade",
                       "Gera conteúdos, mensagens ou estratégias e avalia os resultados para acompanhares a qualidade.",
                       icon=":material/analytics:")
        return
    st.dataframe(pd.DataFrame([{
        "Tarefa": q.label, "Fornecedor": "Demonstração" if q.provider == "demo" else "IA local", "Chamadas": q.calls,
        "Falhas": q.failures, "Sucesso (%)": q.success_rate, "Avaliações": q.ratings,
        "Positivas (%)": q.positive_rate if q.positive_rate is not None else "—",
        "Tempo médio (s)": q.avg_duration_s if q.avg_duration_s is not None else "—",
    } for q in summary]), hide_index=True)
    comments = ctx.services.generations.recent_comments()
    if comments:
        st.markdown("**Comentários recentes**")
        for c in comments:
            st.markdown(f"- {format_datetime(c.created_at)} · {c.task}")
            st.text(c.feedback_comment)


def _account_tab(ctx: AppContext) -> None:
    user = ctx.accounts.get(ctx.user.id)
    st.markdown(f"**{ui.escape_markdown(user.display_name)}** · {ui.escape_markdown(user.email or 'sem email')}")
    st.caption("Tipo de perfil escolhido no início: " + {"person": "pessoal", "company": "empresa"}.get(
        user.profile_type or "", "—") + " (podes mudar na página Perfil).")

    st.markdown("#### Palavra-passe")
    if user.password_hash:
        with st.form("set_password", clear_on_submit=True):
            current = st.text_input("Palavra-passe atual", type="password", autocomplete="current-password")
            new = st.text_input("Nova palavra-passe", type="password", autocomplete="new-password",
                                help="Pelo menos 8 caracteres, com letras e números.")
            if st.form_submit_button("Alterar palavra-passe", icon=":material/key:"):
                ok, _ = ui.run_action(ctx, lambda: ctx.accounts.change_password(user.id, current, new))
                if ok:
                    ui.flash("Palavra-passe alterada.")
                    st.rerun()
    else:
        st.caption("Esta conta foi criada com o LinkedIn. Define um email e uma palavra-passe para poderes entrar "
                   "também sem o LinkedIn.")
        with st.form("set_email_password", clear_on_submit=True):
            email = st.text_input("Email", autocomplete="email")
            new = st.text_input("Palavra-passe", type="password", autocomplete="new-password")
            if st.form_submit_button("Guardar", icon=":material/key:"):
                ok, _ = ui.run_action(ctx, lambda: ctx.accounts.set_email_and_password(user.id, email, new))
                if ok:
                    ui.flash("Email e palavra-passe definidos.")
                    st.rerun()

    st.markdown("#### LinkedIn")
    if not ctx.linkedin.configured:
        st.info("A ligação ao LinkedIn não está configurada. Segue os passos de docs/LINKEDIN_SETUP.md (aplicação "
                "gratuita no LinkedIn Developer Portal) e reinicia a aplicação.", icon=":material/link_off:")
    else:
        if user.linkedin_sub:
            st.success("Conta associada ao LinkedIn.", icon=":material/link:")
        if ctx.linkedin_token is not None:
            st.caption("LinkedIn ligado nesta sessão: podes publicar diretamente as publicações aprovadas no calendário.")
        else:
            st.caption("Liga o LinkedIn para associar a conta e poderes publicar diretamente (a ligação dura até "
                       "terminares a sessão).")
            if "set_li_state" not in st.session_state:
                st.session_state["set_li_state"] = ctx.accounts.create_oauth_state("connect", ctx.user.id)
            auth.linkedin_button(LinkedInOAuth(ctx.linkedin).authorization_url(st.session_state["set_li_state"]),
                                 "Ligar o LinkedIn")
        if user.linkedin_sub and st.button("Desassociar o LinkedIn", icon=":material/link_off:"):
            ok, _ = ui.run_action(ctx, lambda: ctx.accounts.unlink_linkedin(user.id))
            if ok:
                clear_linkedin_session()
                ui.flash("LinkedIn desassociado desta conta.")
                st.rerun()

    st.markdown("#### Sessão e conta")
    c1, c2 = st.columns(2)
    if c1.button("Terminar sessão", icon=":material/logout:", width="stretch"):
        end_session()
        st.rerun()
    if c2.button("Eliminar a minha conta", icon=":material/person_remove:", width="stretch"):
        _confirm_delete_account(ctx)


@st.dialog("Eliminar conta")
def _confirm_delete_account(ctx: AppContext) -> None:
    st.error("Vais eliminar a tua conta e todos os teus dados (perfil, publicações, prospeção, CRM, dados importados "
             "do LinkedIn e a demonstração). Esta ação não pode ser anulada. Exporta primeiro os dados se precisares.")
    typed = st.text_input("Para confirmar, escreve ELIMINAR")
    c1, c2 = st.columns(2)
    if c1.button("Eliminar definitivamente", type="primary", disabled=typed.strip() != "ELIMINAR"):
        close_user_databases(ctx.user.id)
        ok, _ = ui.run_action(ctx, lambda: ctx.accounts.delete_account(ctx.user.id, users_dir()))
        if ok:
            end_session()
            st.rerun()
    if c2.button("Cancelar"):
        st.rerun()


def render() -> None:
    ctx = require_context()
    ui.page_header("Definições", "Conta, IA, dados e regras de negócio.")
    tabs = st.tabs(["Conta", "IA", "Dados", "Lead Scoring", "Limites", "Qualidade da IA", "Privacidade"],
                   key="set_tabs")
    with tabs[0]:
        _account_tab(ctx)
    with tabs[1]:
        _ai_tab(ctx)
    with tabs[2]:
        _data_tab(ctx)
    with tabs[3]:
        if ctx.services.profile.get() is None:
            st.info("Configura primeiro o perfil: os critérios dependem do perfil de cliente ideal.")
        _scoring_tab(ctx)
    with tabs[4]:
        _limits_tab(ctx)
    with tabs[5]:
        _quality_tab(ctx)
    with tabs[6]:
        st.markdown(PRIVACY_NOTICE)
