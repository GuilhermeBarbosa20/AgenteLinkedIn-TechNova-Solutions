"""Agente de conversa: conversa com o utilizador sobre o que quer publicar e devolve propostas concretas.

O agente só lê dados (perfil, estratégia ativa, estatísticas importadas do LinkedIn e calendário) e devolve texto.
Guardar e publicar são ações separadas, sempre feitas pelo utilizador na interface.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from growth_agent.ai.engine import AIEngine, StructuredResult
from growth_agent.ai.prompts import agent as agent_prompt
from growth_agent.constants import POST_STATUS_LABELS
from growth_agent.schemas.ai_outputs import AgentProposal, AgentTurn
from growth_agent.services.content_service import ContentService
from growth_agent.services.errors import ValidationFailed
from growth_agent.services.linkedin_data_service import LinkedInDataService
from growth_agent.services.media_service import MediaService
from growth_agent.services.profile_service import ProfileService
from growth_agent.services.strategy_service import StrategyService
from growth_agent.utils.dates import format_date, today_local

MAX_MESSAGE_CHARS = 2000
_MEDIA_WORDS = (("poll", ("sondagem", "inquérito rápido", "votação")),
                ("carousel", ("carrossel", "carousel", "diapositivos", "slides")),
                ("card", ("gráfico", "imagem", "cartão", "visual")))


def requested_media(message: str) -> str:
    """Formato pedido explicitamente na mensagem (``poll``, ``carousel``, ``card``) ou ``""``."""
    lowered = message.lower()
    for media, words in _MEDIA_WORDS:
        if any(word in lowered for word in words):
            return media
    return ""


class AgentService:
    def __init__(self, profiles: ProfileService, strategies: StrategyService, content: ContentService,
                 linkedin: LinkedInDataService, media: MediaService, *, field_limit: int = 4000) -> None:
        self.profiles = profiles
        self.strategies = strategies
        self.content = content
        self.linkedin = linkedin
        self.media = media
        self.field_limit = field_limit

    def _strategy_summary(self) -> str:
        pillars = self.strategies.pillars()
        themes = self.strategies.themes()
        parts = []
        if pillars:
            parts.append("Pilares: " + "; ".join(pillars))
        if themes:
            parts.append("Temas sugeridos: " + "; ".join(themes[:10]))
        return "\n".join(parts)

    def _calendar_summary(self) -> str:
        posts = self.content.upcoming(limit=10)
        return "\n".join(f"- {format_date(p.planned_date)} · {POST_STATUS_LABELS.get(p.status, p.status)} · {p.title}"
                         for p in posts)

    def turn(self, engine: AIEngine, message: str, history: Sequence[Mapping[str, str]]) -> StructuredResult[AgentTurn]:
        message = message.strip()
        if not message:
            raise ValidationFailed("Escreve uma mensagem para o agente.")
        if len(message) > MAX_MESSAGE_CHARS:
            raise ValidationFailed(f"A mensagem tem {len(message)} caracteres; o máximo é {MAX_MESSAGE_CHARS}.")
        profile = ProfileService.as_context(self.profiles.require())
        request = agent_prompt.build_turn(
            profile, message=message, history=[{"role": h["role"], "content": h["content"]} for h in history],
            strategy=self._strategy_summary(), stats=self.linkedin.analysis_context(),
            calendar=self._calendar_summary(), today=format_date(today_local()), field_limit=self.field_limit,
        )
        result = engine.structured(request, AgentTurn)
        proposal = result.data.proposal
        if proposal is not None:
            self._complete_media(engine, proposal, requested_media(message))
            if proposal.card is not None:
                proposal.card = self.media.safe_card(proposal.card, proposal.text)
        return result

    def _complete_media(self, engine: AIEngine, proposal: AgentProposal, requested: str) -> None:
        """Se o utilizador pediu explicitamente um formato e a proposta não o traz (comum em modelos locais
        pequenos), gera-o com o prompt dedicado a partir do texto da proposta."""
        if not requested or (proposal.media == requested and getattr(proposal, requested) is not None):
            return
        source = proposal.text or proposal.title
        if requested == "poll":
            proposal.poll = self.media.poll_draft(engine, source).data
        elif requested == "carousel":
            proposal.carousel = self.media.carousel_text(engine, source, slides=6).data
        else:
            proposal.card = self.media.card_text(engine, source).data
        proposal.media = requested  # type: ignore[assignment]
