"""Mensagens comerciais: geração com IA, aprovação humana obrigatória e registo de envio manual."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from pydantic import ValidationError
from sqlalchemy import select

from growth_agent.ai.engine import AIEngine, StructuredResult, TextResult
from growth_agent.ai.prompts import messages as message_prompt
from growth_agent.constants import (
    MESSAGE_STATUS_LABELS,
    MESSAGE_TYPE_LABELS,
    MESSAGE_TYPES_REQUIRING_HISTORY,
    STAGE_ORDER,
    InteractionKind,
    MessageStatus,
    MessageType,
    OpportunityStage,
)
from growth_agent.db import Database
from growth_agent.db.models import CommercialMessage
from growth_agent.schemas.ai_outputs import TextAlternatives
from growth_agent.schemas.inputs import MESSAGE_BRIEF_LABELS, MessageBrief
from growth_agent.services.crm_service import CRMService
from growth_agent.services.errors import (
    InvalidTransition,
    NotFound,
    ValidationFailed,
    translate_validation_error,
)
from growth_agent.services.profile_service import ProfileService
from growth_agent.services.prospect_service import ProspectService
from growth_agent.services.quality_checks import QualityReport, check_message
from growth_agent.utils.dates import today_local, utcnow


@dataclass
class SendResult:
    message: CommercialMessage
    interaction_id: int
    opportunity_id: int | None
    stage_changed: bool
    opportunity_created: bool


def validate_message_brief(data: dict) -> MessageBrief:
    try:
        return MessageBrief(**data)
    except ValidationError as exc:
        raise translate_validation_error(exc, MESSAGE_BRIEF_LABELS) from exc


class MessageService:
    def __init__(self, db: Database, profiles: ProfileService, prospects: ProspectService, crm: CRMService,
                 *, field_limit: int = 4000) -> None:
        self.db = db
        self.profiles = profiles
        self.prospects = prospects
        self.crm = crm
        self.field_limit = field_limit

    # --- Geração ------------------------------------------------------------------------------

    def _check_brief(self, prospect_id: int, brief: MessageBrief) -> None:
        if brief.message_type in MESSAGE_TYPES_REQUIRING_HISTORY and not self.crm.has_contact_history(prospect_id):
            raise ValidationFailed(
                f"«{MESSAGE_TYPE_LABELS[brief.message_type]}» pressupõe um contacto anterior, mas não há interações "
                "registadas com esta empresa. Regista a interação no CRM ou escolhe «Apresentação inicial»."
            )
        if brief.message_type == MessageType.OBJECTION_REPLY and not brief.extra_context.strip():
            raise ValidationFailed("Descreve a objeção recebida no campo «Contexto adicional».")

    def _inputs(self, prospect_id: int) -> tuple[dict, dict, list[dict]]:
        profile = ProfileService.as_context(self.profiles.require())
        prospect = ProspectService.context(self.prospects.get(prospect_id))
        history = self.crm.interactions_for_prompt(prospect_id)
        return profile, prospect, history

    def generate(self, engine: AIEngine, prospect_id: int, brief: MessageBrief) -> TextResult:
        self._check_brief(prospect_id, brief)
        profile, prospect, history = self._inputs(prospect_id)
        request = message_prompt.build_generate(profile, prospect, brief.model_dump(mode="json"), history,
                                                field_limit=self.field_limit)
        return engine.text(request)

    def alternatives(self, engine: AIEngine, prospect_id: int, brief: MessageBrief) -> StructuredResult[TextAlternatives]:
        self._check_brief(prospect_id, brief)
        profile, prospect, history = self._inputs(prospect_id)
        request = message_prompt.build_alternatives(profile, prospect, brief.model_dump(mode="json"), history,
                                                    field_limit=self.field_limit)
        return engine.structured(request, TextAlternatives)

    def transform(self, engine: AIEngine, prospect_id: int, text: str, operation: str,
                  instruction: str = "") -> TextResult:
        if not text.strip():
            raise ValidationFailed("Não há texto para transformar.")
        if operation == "custom" and not instruction.strip():
            raise ValidationFailed("Escreve a instrução que queres aplicar.")
        profile, prospect, history = self._inputs(prospect_id)
        request = message_prompt.build_transform(profile, prospect, text, operation, history,
                                                 instruction=instruction, field_limit=self.field_limit)
        return engine.text(request)

    def quality(self, prospect_id: int, text: str, *, char_limit: int, extra_context: str = "") -> QualityReport:
        prospect = ProspectService.context(self.prospects.get(prospect_id))
        profile = self.profiles.get()
        history = self.crm.interactions_for_prompt(prospect_id, limit=50)
        context_parts = [str(v) for v in prospect.values()] + [extra_context]
        context_parts += [h["summary"] for h in history]
        if profile is not None:
            context_parts += [str(v) for v in ProfileService.as_context(profile).values()]
        return check_message(text, context="\n".join(context_parts), char_limit=char_limit,
                             has_contact_history=self.crm.has_contact_history(prospect_id),
                             recipient=prospect["company_name"] or "")

    # --- Ciclo de vida -------------------------------------------------------------------------------

    def save_draft(self, prospect_id: int, content: str, brief: MessageBrief, *, provider: str = "manual",
                   model: str = "", prompt_version: str = "") -> CommercialMessage:
        if not content.strip():
            raise ValidationFailed("A mensagem está vazia.")
        if len(content) > 8000:
            raise ValidationFailed("A mensagem é demasiado longa.")
        self.prospects.get(prospect_id)
        active = self.crm.active_for_prospect(prospect_id)
        with self.db.session() as s:
            msg = CommercialMessage(
                prospect_id=prospect_id,
                opportunity_id=active.id if active else None,
                message_type=brief.message_type,
                objective=brief.objective,
                tone=brief.tone,
                content=content.strip(),
                status=MessageStatus.DRAFT,
                provider=provider,
                model=model,
                prompt_version=prompt_version,
            )
            s.add(msg)
            s.flush()
            return msg

    def get(self, message_id: int) -> CommercialMessage:
        with self.db.session() as s:
            msg = s.get(CommercialMessage, message_id)
            if msg is None:
                raise NotFound("A mensagem já não existe.")
            return msg

    def update_content(self, message_id: int, content: str) -> CommercialMessage:
        """Editar uma mensagem aprovada devolve-a a rascunho: a aprovação refere-se a um texto concreto."""
        if not content.strip():
            raise ValidationFailed("A mensagem está vazia.")
        with self.db.session() as s:
            msg = s.get(CommercialMessage, message_id)
            if msg is None:
                raise NotFound("A mensagem já não existe.")
            if msg.status in (MessageStatus.SENT, MessageStatus.DISCARDED):
                raise InvalidTransition("Mensagens enviadas ou descartadas não podem ser editadas.")
            if content.strip() != msg.content and msg.status == MessageStatus.APPROVED:
                msg.status = MessageStatus.DRAFT
                msg.approved_at = None
            msg.content = content.strip()
            return msg

    def approve(self, message_id: int, *, confirmed: bool) -> CommercialMessage:
        if not confirmed:
            raise ValidationFailed("Confirma que reviste a mensagem antes de a aprovar.")
        with self.db.session() as s:
            msg = s.get(CommercialMessage, message_id)
            if msg is None:
                raise NotFound("A mensagem já não existe.")
            if msg.status != MessageStatus.DRAFT:
                raise InvalidTransition(f"Só é possível aprovar rascunhos (estado atual: {MESSAGE_STATUS_LABELS[msg.status]}).")
            msg.status = MessageStatus.APPROVED
            msg.approved_at = utcnow()
            return msg

    @staticmethod
    def can_copy(msg: CommercialMessage) -> bool:
        return msg.status in (MessageStatus.APPROVED, MessageStatus.SENT)

    def discard(self, message_id: int) -> CommercialMessage:
        with self.db.session() as s:
            msg = s.get(CommercialMessage, message_id)
            if msg is None:
                raise NotFound("A mensagem já não existe.")
            if msg.status == MessageStatus.SENT:
                raise InvalidTransition("Uma mensagem já enviada não pode ser descartada.")
            msg.status = MessageStatus.DISCARDED
            return msg

    def mark_sent(self, message_id: int, *, sent_on: date, update_stage: bool = True) -> SendResult:
        """Regista que a mensagem foi enviada manualmente fora da aplicação (nunca envia nada).

        Operação atómica: interação, oportunidade e estado da mensagem são gravados juntos ou não são gravados.
        """
        if sent_on > today_local():
            raise ValidationFailed("A data de envio não pode ser no futuro.")
        with self.db.session() as s:
            msg = s.get(CommercialMessage, message_id)
            if msg is None:
                raise NotFound("A mensagem já não existe.")
            if msg.status != MessageStatus.APPROVED:
                raise InvalidTransition("Só mensagens aprovadas podem ser marcadas como enviadas.")
            opportunity = self.crm.active_in(s, msg.prospect_id)
            created = False
            stage_changed = False
            if update_stage:
                if opportunity is None:
                    opportunity = self.crm.create_in(s, msg.prospect_id, stage=OpportunityStage.CONTACTED,
                                                     next_action="Aguardar resposta à mensagem enviada")
                    created = True
                elif STAGE_ORDER.index(OpportunityStage(opportunity.stage)) < STAGE_ORDER.index(
                        OpportunityStage.CONTACTED):
                    self.crm.change_stage_in(s, opportunity, OpportunityStage.CONTACTED)
                    stage_changed = True
            interaction = self.crm.add_interaction_in(
                s,
                msg.prospect_id,
                kind=InteractionKind.MESSAGE,
                occurred_on=sent_on,
                summary=f"{MESSAGE_TYPE_LABELS.get(msg.message_type, msg.message_type)} enviada manualmente.",
                opportunity_id=opportunity.id if opportunity is not None else None,
                message_id=msg.id,
            )
            msg.status = MessageStatus.SENT
            msg.sent_on = sent_on
            if opportunity is not None:
                msg.opportunity_id = opportunity.id
            s.flush()
            return SendResult(msg, interaction.id, opportunity.id if opportunity else None, stage_changed, created)

    def delete(self, message_id: int) -> None:
        with self.db.session() as s:
            msg = s.get(CommercialMessage, message_id)
            if msg is None:
                raise NotFound("A mensagem já não existe.")
            s.delete(msg)

    def list(self, *, prospect_id: int | None = None, statuses: list[str] | None = None) -> list[CommercialMessage]:
        with self.db.session() as s:
            stmt = select(CommercialMessage)
            if prospect_id is not None:
                stmt = stmt.where(CommercialMessage.prospect_id == prospect_id)
            if statuses:
                stmt = stmt.where(CommercialMessage.status.in_(statuses))
            return list(s.scalars(stmt.order_by(CommercialMessage.id.desc())))
