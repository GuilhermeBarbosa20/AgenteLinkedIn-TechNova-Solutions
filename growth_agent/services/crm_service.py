"""CRM comercial: oportunidades, fases, interações e histórico de alterações."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from growth_agent.constants import (
    ACTIVE_STAGES,
    CLOSED_STAGES,
    INTERACTION_LABELS,
    STAGE_LABELS,
    STAGE_ORDER,
    InteractionKind,
    OpportunityStage,
)
from growth_agent.db import Database
from growth_agent.db.models import Interaction, LeadScore, Opportunity, OpportunityHistory, Prospect
from growth_agent.services.errors import InvalidTransition, NotFound, ValidationFailed
from growth_agent.utils.dates import format_date, today_local, utcnow

FIELD_LABELS = {
    "stage": "Fase",
    "next_action": "Próxima ação",
    "follow_up_date": "Data de seguimento",
    "notes": "Notas",
    "estimated_value": "Valor estimado",
    "lost_reason": "Motivo da perda",
    "created": "Criação",
}


@dataclass
class OpportunityRow:
    id: int
    prospect_id: int
    company_name: str
    contact_name: str
    contact_role: str
    sector: str
    score: int | None
    stage: str
    next_action: str
    follow_up_date: date | None
    last_interaction: date | None
    estimated_value: float | None
    notes: str
    lost_reason: str
    overdue: bool


def _display(field: str, value: object) -> str:
    if value is None or value == "":
        return "—"
    if field == "stage":
        return STAGE_LABELS.get(str(value), str(value))
    if isinstance(value, date):
        return format_date(value)
    if field == "estimated_value":
        return f"{float(value):,.2f} €".replace(",", " ").replace(".", ",")
    return str(value)


class CRMService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # --- Criação ---------------------------------------------------------------------

    def _active_for(self, s: Session, prospect_id: int) -> Opportunity | None:
        stmt = select(Opportunity).where(Opportunity.prospect_id == prospect_id, Opportunity.stage.in_(ACTIVE_STAGES))
        return s.scalars(stmt.limit(1)).first()

    def create(self, prospect_id: int, *, stage: str = OpportunityStage.IDENTIFIED, next_action: str = "",
               follow_up_date: date | None = None, notes: str = "", estimated_value: float | None = None) -> Opportunity:
        with self.db.session() as s:
            return self.create_in(s, prospect_id, stage=stage, next_action=next_action,
                                  follow_up_date=follow_up_date, notes=notes, estimated_value=estimated_value)

    def create_in(self, s: Session, prospect_id: int, *, stage: str = OpportunityStage.IDENTIFIED,
                  next_action: str = "", follow_up_date: date | None = None, notes: str = "",
                  estimated_value: float | None = None) -> Opportunity:
        """Versão transacional: usa a sessão de quem chama (operações atómicas entre módulos)."""
        if stage not in ACTIVE_STAGES:
            raise ValidationFailed("Uma oportunidade nova tem de começar numa fase ativa.")
        if estimated_value is not None and estimated_value < 0:
            raise ValidationFailed("O valor estimado não pode ser negativo.")
        if s.get(Prospect, prospect_id) is None:
            raise NotFound("O potencial cliente já não existe.")
        if self._active_for(s, prospect_id):
            raise ValidationFailed("Já existe uma oportunidade ativa para esta empresa.")
        opp = Opportunity(prospect_id=prospect_id, stage=stage, next_action=next_action.strip()[:300],
                          follow_up_date=follow_up_date, notes=notes.strip(), estimated_value=estimated_value)
        s.add(opp)
        s.flush()
        s.add(OpportunityHistory(opportunity_id=opp.id, field="created", old_value="",
                                 new_value=STAGE_LABELS[stage]))
        return opp

    def active_for_prospect(self, prospect_id: int) -> Opportunity | None:
        with self.db.session() as s:
            return self._active_for(s, prospect_id)

    def active_in(self, s: Session, prospect_id: int) -> Opportunity | None:
        return self._active_for(s, prospect_id)

    def latest_for_prospect(self, prospect_id: int) -> Opportunity | None:
        with self.db.session() as s:
            stmt = select(Opportunity).where(Opportunity.prospect_id == prospect_id).order_by(Opportunity.id.desc())
            return s.scalars(stmt.limit(1)).first()

    def get(self, opportunity_id: int) -> Opportunity:
        with self.db.session() as s:
            opp = s.get(Opportunity, opportunity_id)
            if opp is None:
                raise NotFound("A oportunidade já não existe.")
            return opp

    # --- Alterações (com histórico) --------------------------------------------------------

    @staticmethod
    def _record(s: Session, opp: Opportunity, field: str, old: object, new: object) -> None:
        if old == new:
            return
        s.add(OpportunityHistory(opportunity_id=opp.id, field=field, old_value=_display(field, old),
                                 new_value=_display(field, new)))

    def update_details(self, opportunity_id: int, *, next_action: str, follow_up_date: date | None, notes: str,
                       estimated_value: float | None) -> Opportunity:
        if estimated_value is not None and estimated_value < 0:
            raise ValidationFailed("O valor estimado não pode ser negativo.")
        if len(next_action) > 300:
            raise ValidationFailed("A próxima ação não pode ter mais de 300 caracteres.")
        with self.db.session() as s:
            opp = s.get(Opportunity, opportunity_id)
            if opp is None:
                raise NotFound("A oportunidade já não existe.")
            changes = {
                "next_action": next_action.strip(),
                "follow_up_date": follow_up_date,
                "notes": notes.strip(),
                "estimated_value": estimated_value,
            }
            for field, value in changes.items():
                self._record(s, opp, field, getattr(opp, field), value)
                setattr(opp, field, value)
            return opp

    def change_stage(self, opportunity_id: int, new_stage: str, *, lost_reason: str = "") -> Opportunity:
        with self.db.session() as s:
            opp = s.get(Opportunity, opportunity_id)
            if opp is None:
                raise NotFound("A oportunidade já não existe.")
            return self.change_stage_in(s, opp, new_stage, lost_reason=lost_reason)

    def change_stage_in(self, s: Session, opp: Opportunity, new_stage: str, *, lost_reason: str = "") -> Opportunity:
        if new_stage not in STAGE_ORDER:
            raise InvalidTransition("Fase comercial inválida.")
        if opp.stage == new_stage:
            return opp
        if new_stage == OpportunityStage.LOST and not lost_reason.strip():
            raise ValidationFailed("Indica o motivo da perda antes de marcar a oportunidade como «Perdido».")
        if new_stage in ACTIVE_STAGES and opp.stage in CLOSED_STAGES:
            other = self._active_for(s, opp.prospect_id)
            if other is not None and other.id != opp.id:
                raise ValidationFailed("Já existe outra oportunidade ativa para esta empresa.")
        self._record(s, opp, "stage", opp.stage, new_stage)
        opp.stage = new_stage
        opp.stage_changed_at = utcnow()
        opp.closed_at = utcnow() if new_stage in CLOSED_STAGES else None
        if new_stage == OpportunityStage.LOST:
            self._record(s, opp, "lost_reason", opp.lost_reason, lost_reason.strip())
            opp.lost_reason = lost_reason.strip()[:300]
        elif opp.lost_reason:
            opp.lost_reason = ""
        return opp

    def move(self, opportunity_id: int, direction: int) -> Opportunity:
        """Avança ou recua uma fase entre as fases ativas e «Ganho» (a perda exige motivo)."""
        opp = self.get(opportunity_id)
        flow = [*ACTIVE_STAGES, OpportunityStage.WON]
        if opp.stage not in flow:
            raise InvalidTransition("Reabre primeiro a oportunidade para a mover.")
        idx = flow.index(OpportunityStage(opp.stage)) + direction
        if not 0 <= idx < len(flow):
            raise InvalidTransition("A oportunidade já está na primeira ou na última fase.")
        return self.change_stage(opportunity_id, flow[idx])

    def delete(self, opportunity_id: int) -> None:
        with self.db.session() as s:
            opp = s.get(Opportunity, opportunity_id)
            if opp is None:
                raise NotFound("A oportunidade já não existe.")
            s.delete(opp)

    def history(self, opportunity_id: int) -> list[OpportunityHistory]:
        with self.db.session() as s:
            stmt = (select(OpportunityHistory).where(OpportunityHistory.opportunity_id == opportunity_id)
                    .order_by(OpportunityHistory.id.desc()))
            return list(s.scalars(stmt))

    @staticmethod
    def field_label(field: str) -> str:
        return FIELD_LABELS.get(field, field)

    # --- Interações ------------------------------------------------------------------------

    def add_interaction(self, prospect_id: int, *, kind: str, occurred_on: date, summary: str,
                        opportunity_id: int | None = None, message_id: int | None = None) -> Interaction:
        with self.db.session() as s:
            return self.add_interaction_in(s, prospect_id, kind=kind, occurred_on=occurred_on, summary=summary,
                                           opportunity_id=opportunity_id, message_id=message_id)

    def add_interaction_in(self, s: Session, prospect_id: int, *, kind: str, occurred_on: date, summary: str,
                           opportunity_id: int | None = None, message_id: int | None = None) -> Interaction:
        if kind not in INTERACTION_LABELS:
            raise ValidationFailed("Tipo de interação inválido.")
        if not summary.strip():
            raise ValidationFailed("Escreve um resumo da interação.")
        if len(summary) > 2000:
            raise ValidationFailed("O resumo não pode ter mais de 2000 caracteres.")
        if occurred_on > today_local():
            raise ValidationFailed("A data da interação não pode ser no futuro. Usa a próxima ação para planear.")
        if s.get(Prospect, prospect_id) is None:
            raise NotFound("O potencial cliente já não existe.")
        if opportunity_id is None:
            active = self._active_for(s, prospect_id)
            opportunity_id = active.id if active else None
        row = Interaction(prospect_id=prospect_id, opportunity_id=opportunity_id, message_id=message_id,
                          kind=kind, occurred_on=occurred_on, summary=summary.strip())
        s.add(row)
        s.flush()
        return row

    def interactions(self, prospect_id: int) -> list[Interaction]:
        with self.db.session() as s:
            stmt = (select(Interaction).where(Interaction.prospect_id == prospect_id)
                    .order_by(Interaction.occurred_on, Interaction.id))
            return list(s.scalars(stmt))

    def interactions_for_prompt(self, prospect_id: int, limit: int = 10) -> list[dict[str, str]]:
        rows = self.interactions(prospect_id)[-limit:]
        return [{"date": format_date(r.occurred_on), "kind": INTERACTION_LABELS.get(r.kind, r.kind),
                 "summary": r.summary} for r in rows]

    def has_contact_history(self, prospect_id: int) -> bool:
        return any(r.kind != InteractionKind.NOTE for r in self.interactions(prospect_id))

    def delete_interaction(self, interaction_id: int) -> None:
        with self.db.session() as s:
            row = s.get(Interaction, interaction_id)
            if row is None:
                raise NotFound("A interação já não existe.")
            s.delete(row)

    # --- Listagens ---------------------------------------------------------------------------

    def rows(self, *, stages: list[str] | None = None, search: str = "", only_overdue: bool = False,
             sectors: list[str] | None = None, today: date | None = None) -> list[OpportunityRow]:
        today = today or today_local()
        with self.db.session() as s:
            latest_score = (select(LeadScore.prospect_id, func.max(LeadScore.id).label("sid"))
                            .group_by(LeadScore.prospect_id).subquery())
            last_interaction = (select(Interaction.prospect_id, func.max(Interaction.occurred_on).label("last"))
                                .group_by(Interaction.prospect_id).subquery())
            stmt = (select(Opportunity, Prospect, LeadScore.total, last_interaction.c.last)
                    .join(Prospect, Prospect.id == Opportunity.prospect_id)
                    .outerjoin(latest_score, latest_score.c.prospect_id == Prospect.id)
                    .outerjoin(LeadScore, LeadScore.id == latest_score.c.sid)
                    .outerjoin(last_interaction, last_interaction.c.prospect_id == Prospect.id))
            if stages:
                stmt = stmt.where(Opportunity.stage.in_(stages))
            if sectors:
                stmt = stmt.where(Prospect.sector.in_(sectors))
            if search.strip():
                like = f"%{search.strip()}%"
                stmt = stmt.where(Prospect.company_name.ilike(like) | Prospect.contact_name.ilike(like)
                                  | Opportunity.notes.ilike(like) | Opportunity.next_action.ilike(like))
            results = s.execute(stmt).all()
        rows: list[OpportunityRow] = []
        for opp, prospect, score, last in results:
            overdue = bool(opp.follow_up_date and opp.follow_up_date < today and opp.stage in ACTIVE_STAGES)
            if only_overdue and not overdue:
                continue
            rows.append(OpportunityRow(
                id=opp.id, prospect_id=prospect.id, company_name=prospect.company_name,
                contact_name=prospect.contact_name, contact_role=prospect.contact_role, sector=prospect.sector,
                score=score, stage=opp.stage, next_action=opp.next_action, follow_up_date=opp.follow_up_date,
                last_interaction=last, estimated_value=opp.estimated_value, notes=opp.notes,
                lost_reason=opp.lost_reason, overdue=overdue,
            ))
        rows.sort(key=lambda r: (STAGE_ORDER.index(OpportunityStage(r.stage)),
                                 r.follow_up_date or date.max, r.company_name.lower()))
        return rows

    def overdue(self, today: date | None = None) -> list[OpportunityRow]:
        return self.rows(only_overdue=True, today=today)
