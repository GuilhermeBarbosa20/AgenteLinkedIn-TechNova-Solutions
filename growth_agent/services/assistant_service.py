"""Assistente central: encaminhamento determinístico para funções internas só de leitura + resposta da IA.

Decisão técnica: em vez de deixar o modelo escolher ferramentas ("tool calling"), pouco fiável em
modelos locais pequenos, um encaminhador por palavras-chave escolhe as funções de leitura. O
resultado é previsível, testável e fácil de explicar, e o assistente nunca altera dados.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select

from growth_agent.ai.engine import AIEngine, TextResult
from growth_agent.ai.prompts import assistant as assistant_prompt
from growth_agent.constants import (
    MESSAGE_STATUS_LABELS,
    MESSAGE_TYPE_LABELS,
    POST_STATUS_LABELS,
    STAGE_LABELS,
)
from growth_agent.db import Database
from growth_agent.db.models import AIConversation, AIMessage
from growth_agent.services.content_service import ContentService
from growth_agent.services.crm_service import CRMService
from growth_agent.services.errors import NotFound, ValidationFailed
from growth_agent.services.message_service import MessageService
from growth_agent.services.profile_service import ProfileService
from growth_agent.services.prospect_service import ProspectService
from growth_agent.services.strategy_service import StrategyService
from growth_agent.utils.dates import format_date, today_local
from growth_agent.utils.text import normalize

HISTORY_MESSAGES = 6
MAX_QUESTION_CHARS = 1500

SUGGESTED_QUESTIONS = [
    "Que conteúdos devo publicar esta semana?",
    "Qual é o meu público-alvo prioritário?",
    "Quais são os potenciais clientes mais relevantes?",
    "Que oportunidades precisam de acompanhamento?",
    "Que temas devo explorar no LinkedIn?",
    "Como posso melhorar a minha estratégia B2B?",
    "Como posso melhorar a minha última mensagem comercial?",
]


@dataclass
class ToolResult:
    name: str
    label: str
    text: str
    suggestion: str = ""
    primary: bool = True  # False = apenas contexto (não é o foco da pergunta)

    def as_dict(self) -> dict[str, str]:
        return {"name": self.name, "label": self.label, "text": self.text, "suggestion": self.suggestion,
                "primary": "1" if self.primary else "0"}


@dataclass
class AssistantAnswer:
    text: str
    sources: list[dict[str, Any]]
    result: TextResult
    warnings: list[str]


ROUTES: list[tuple[tuple[str, ...], list[str]]] = [
    (("publicar", "publicacao", "publicacoes", "conteudo", "conteudos", "post", "semana", "calendario"),
     ["upcoming_posts", "strategy"]),
    (("tema", "temas", "linkedin", "pilar", "pilares", "explorar"), ["strategy", "recent_posts"]),
    (("publico", "cliente ideal", "alvo", "persona", "segmento"), ["icp"]),
    (("potenciais clientes", "potencial cliente", "leads", "lead", "prospe", "relevantes", "pontuacao",
      "qualificad"), ["top_prospects"]),
    (("mensagem", "mensagens", "abordagem", "email"), ["recent_messages"]),
    (("oportunidade", "oportunidades", "acompanhamento", "seguimento", "follow", "pipeline", "crm", "reuniao"),
     ["overdue_followups", "pipeline"]),
    (("estrategia", "b2b", "melhorar", "crescer", "vendas", "marketing"), ["strategy", "pipeline", "top_prospects"]),
]


_NO_OVERDUE_RE = re.compile(r"\bn(?:enhum|enhuma|ao ha|ao existem?)\b[^.\n]{0,60}\batras", re.IGNORECASE)


def consistency_warnings(answer: str, sources: list[Any]) -> list[str]:
    """Deteta contradições entre a resposta da IA e os dados calculados pela aplicação."""
    warnings: list[str] = []
    for source in sources:
        if not isinstance(source, dict) or source.get("name") != "overdue_followups":
            continue
        overdue = source.get("text", "").count("EM ATRASO")
        if overdue and _NO_OVERDUE_RE.search(normalize(answer)):
            warnings.append(f"A resposta da IA indica que não há atrasos, mas os dados mostram {overdue} seguimento(s) "
                            "em atraso. Confia nos dados exatos apresentados abaixo.")
    return warnings


def route(question: str) -> list[str]:
    """Escolhe as funções de leitura relevantes para a pergunta (determinístico)."""
    text = normalize(question)
    selected: list[str] = []
    for keywords, tools in ROUTES:
        if any(k in text for k in keywords):
            for tool in tools:
                if tool not in selected:
                    selected.append(tool)
    return selected or ["strategy", "pipeline"]


class AssistantService:
    def __init__(self, db: Database, profiles: ProfileService, strategies: StrategyService, content: ContentService,
                 prospects: ProspectService, crm: CRMService, messages: MessageService, *,
                 field_limit: int = 4000) -> None:
        self.db = db
        self.profiles = profiles
        self.strategies = strategies
        self.content = content
        self.prospects = prospects
        self.crm = crm
        self.messages = messages
        self.field_limit = field_limit
        self._tools: dict[str, Callable[[], ToolResult]] = {
            "icp": self._tool_icp,
            "strategy": self._tool_strategy,
            "upcoming_posts": self._tool_upcoming_posts,
            "recent_posts": self._tool_recent_posts,
            "top_prospects": self._tool_top_prospects,
            "overdue_followups": self._tool_overdue,
            "pipeline": self._tool_pipeline,
            "recent_messages": self._tool_recent_messages,
        }

    # --- Funções internas (só leitura) -----------------------------------------------------

    def _tool_icp(self) -> ToolResult:
        p = self.profiles.require()
        ctx = ProfileService.as_context(p)
        text = (f"Público-alvo: {p.target_audience}\nSetores-alvo: {', '.join(p.target_sectors)}\n"
                f"Dimensões: {', '.join(ctx['target_size_labels'])}\nRegiões: {', '.join(p.target_regions)}\n"
                f"Cargos decisores: {', '.join(p.target_roles)}\n"
                f"Problemas dos clientes: {p.customer_pains or '(não indicados)'}")
        return ToolResult("icp", "Perfil de cliente ideal (definido no perfil)", text,
                          "Concentra a prospeção nos cargos decisores e setores indicados no perfil.")

    def _tool_strategy(self) -> ToolResult:
        row = self.strategies.active()
        if row is None:
            return ToolResult("strategy", "Estratégia ativa", "Não existe estratégia ativa.",
                              "Gera uma estratégia na página «Estratégia IA» para orientar os conteúdos.")
        data = StrategyService.parse(row)
        pillars = "\n".join(f"- {p.title}: {p.description}" for p in data.editorial_pillars)
        themes = "\n".join(f"- {t.title}" for t in data.content_themes)
        text = (f"Posicionamento: {data.positioning.description}\nFrequência: {data.posting_frequency.description}\n"
                f"Pilares editoriais:\n{pillars}\nTemas:\n{themes}")
        return ToolResult("strategy", f"Estratégia ativa (versão {row.version})", text)

    def _tool_upcoming_posts(self) -> ToolResult:
        posts = self.content.upcoming(limit=10)
        if not posts:
            return ToolResult("upcoming_posts", "Publicações planeadas", "Não há publicações com data futura.",
                              "Cria pelo menos duas publicações para esta semana a partir dos pilares da estratégia.")
        text = "\n".join(f"- {format_date(p.planned_date)} · {p.title} ({POST_STATUS_LABELS[p.status]})" for p in posts)
        pending = [p for p in posts if p.status in ("draft", "in_review")]
        suggestion = (f"Há {len(pending)} publicação(ões) por aprovar antes da data planeada." if pending else "")
        return ToolResult("upcoming_posts", "Publicações com data futura", text, suggestion)

    def _tool_recent_posts(self) -> ToolResult:
        posts = self.content.list()[:8]
        if not posts:
            return ToolResult("recent_posts", "Publicações existentes", "Ainda não há publicações.")
        text = "\n".join(f"- {p.title} ({POST_STATUS_LABELS[p.status]}, pilar: {p.pillar or '—'})" for p in posts)
        return ToolResult("recent_posts", "Publicações existentes", text)

    def _tool_top_prospects(self) -> ToolResult:
        rows = [r for r in self.prospects.rows() if r.score is not None][:5]
        if not rows:
            return ToolResult("top_prospects", "Potenciais clientes", "Não há potenciais clientes pontuados.",
                              "Importa uma lista de potenciais clientes em CSV na página «Prospeção B2B».")
        text = "\n".join(
            f"- {r.company_name} · {r.score}/100 ({r.qualification}) · {r.sector or 'setor não indicado'} · "
            f"completude {r.completeness}% · CRM: {STAGE_LABELS.get(r.opportunity_stage or '', 'sem oportunidade')}"
            for r in rows)
        without_opp = [r.company_name for r in rows if r.opportunity_stage is None and r.qualification != "Não qualificado"]
        suggestion = (f"Cria oportunidades para: {', '.join(without_opp)}." if without_opp else "")
        return ToolResult("top_prospects", "Potenciais clientes com maior pontuação", text, suggestion)

    def _tool_overdue(self) -> ToolResult:
        rows = self.crm.overdue()
        if not rows:
            return ToolResult("overdue_followups", "Seguimentos em atraso", "Não há seguimentos em atraso.")
        today = today_local()
        text = "\n".join(
            f"- {r.company_name} · {STAGE_LABELS[r.stage]} · seguimento previsto a {format_date(r.follow_up_date)} "
            f"(EM ATRASO há {(today - r.follow_up_date).days} dia(s)) · próxima ação: {r.next_action or '—'}"
            for r in rows)
        return ToolResult("overdue_followups", "Seguimentos em atraso", text,
                          f"Começa pelos {len(rows)} seguimentos em atraso antes de abrir novos contactos.")

    def _tool_pipeline(self) -> ToolResult:
        rows = self.crm.rows()
        if not rows:
            return ToolResult("pipeline", "Pipeline comercial", "Ainda não há oportunidades no CRM.")
        counts: dict[str, int] = {}
        for r in rows:
            counts[r.stage] = counts.get(r.stage, 0) + 1
        text = "\n".join(f"- {STAGE_LABELS[stage]}: {n}" for stage, n in counts.items())
        upcoming = sorted((r for r in rows if r.follow_up_date and r.follow_up_date >= today_local()),
                          key=lambda r: r.follow_up_date)[:5]
        if upcoming:
            text += "\nPróximos seguimentos (ainda não em atraso):\n" + "\n".join(
                f"- {format_date(r.follow_up_date)} · {r.company_name}: {r.next_action or '—'}" for r in upcoming)
        return ToolResult("pipeline", "Pipeline comercial (CRM)", text)

    def _tool_recent_messages(self) -> ToolResult:
        msgs = self.messages.list()[:3]
        if not msgs:
            return ToolResult("recent_messages", "Mensagens comerciais", "Ainda não há mensagens guardadas.")
        parts = []
        for m in msgs:
            prospect = self.prospects.get(m.prospect_id)
            parts.append(f"[{MESSAGE_TYPE_LABELS[m.message_type]} para {prospect.company_name} — "
                         f"{MESSAGE_STATUS_LABELS[m.status]}]\n{m.content}")
        return ToolResult("recent_messages", "Mensagens comerciais mais recentes", "\n\n".join(parts),
                          "Verifica se cada mensagem liga a oferta a uma necessidade identificada e termina com um "
                          "único pedido claro.")

    # --- Conversas ------------------------------------------------------------------------------

    def conversations(self) -> list[AIConversation]:
        with self.db.session() as s:
            return list(s.scalars(select(AIConversation).order_by(AIConversation.id.desc())))

    def new_conversation(self, title: str = "Nova conversa") -> AIConversation:
        with self.db.session() as s:
            convo = AIConversation(title=title[:150])
            s.add(convo)
            s.flush()
            return convo

    def messages_of(self, conversation_id: int) -> list[AIMessage]:
        with self.db.session() as s:
            stmt = select(AIMessage).where(AIMessage.conversation_id == conversation_id).order_by(AIMessage.id)
            return list(s.scalars(stmt))

    def delete_conversation(self, conversation_id: int) -> None:
        with self.db.session() as s:
            convo = s.get(AIConversation, conversation_id)
            if convo is None:
                raise NotFound("A conversa já não existe.")
            s.delete(convo)

    def gather(self, question: str) -> list[ToolResult]:
        """O perfil de cliente ideal entra sempre como contexto; as restantes funções dependem da pergunta."""
        routed = route(question)
        icp = self._tool_icp()
        icp.primary = "icp" in routed
        results = [icp]
        for name in routed:
            if name != "icp":
                results.append(self._tools[name]())
        return results

    def ask(self, engine: AIEngine, conversation_id: int, question: str) -> AssistantAnswer:
        question = question.strip()
        if not question:
            raise ValidationFailed("Escreve uma pergunta.")
        if len(question) > MAX_QUESTION_CHARS:
            raise ValidationFailed(f"A pergunta não pode ter mais de {MAX_QUESTION_CHARS} caracteres.")
        profile = self.profiles.require()
        history = [{"role": m.role, "content": m.content} for m in self.messages_of(conversation_id)][-HISTORY_MESSAGES:]
        tools = self.gather(question)
        request = assistant_prompt.build_answer(ProfileService.as_context(profile), question,
                                                [t.as_dict() for t in tools], history,
                                                today=format_date(today_local()), field_limit=self.field_limit)
        result = engine.text(request)
        sources = [{"name": t.name, "label": t.label, "text": t.text, "primary": t.primary} for t in tools]
        with self.db.session() as s:
            convo = s.get(AIConversation, conversation_id)
            if convo is None:
                raise NotFound("A conversa já não existe.")
            if convo.title == "Nova conversa":
                convo.title = question[:80]
            s.add(AIMessage(conversation_id=conversation_id, role="user", content=question))
            s.add(AIMessage(conversation_id=conversation_id, role="assistant", content=result.text, sources=sources,
                            provider=result.origin.provider, model=result.origin.model))
        return AssistantAnswer(result.text, sources, result, consistency_warnings(result.text, sources))
