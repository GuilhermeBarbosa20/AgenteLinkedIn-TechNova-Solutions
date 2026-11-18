"""CRM: oportunidades, fases, histórico, interações e eliminação."""

from __future__ import annotations

from datetime import timedelta

import pytest

from growth_agent.constants import InteractionKind, OpportunityStage
from growth_agent.services.errors import InvalidTransition, ValidationFailed
from growth_agent.utils.dates import today_local


def test_create_opportunity(services, prospect):
    opp = services.crm.create(prospect.id, next_action="Ligar", estimated_value=1000.0)
    assert opp.stage == OpportunityStage.IDENTIFIED
    history = services.crm.history(opp.id)
    assert history[-1].field == "created"


def test_only_one_active_opportunity_per_company(services, prospect):
    services.crm.create(prospect.id)
    with pytest.raises(ValidationFailed, match="ativa"):
        services.crm.create(prospect.id)


def test_new_opportunity_must_start_active(services, prospect):
    with pytest.raises(ValidationFailed):
        services.crm.create(prospect.id, stage=OpportunityStage.WON)


def test_stage_changes_are_recorded(services, prospect):
    opp = services.crm.create(prospect.id)
    services.crm.change_stage(opp.id, OpportunityStage.QUALIFIED)
    services.crm.change_stage(opp.id, OpportunityStage.MEETING)
    stage_changes = [(h.old_value, h.new_value) for h in services.crm.history(opp.id) if h.field == "stage"]
    assert stage_changes == [("Qualificado", "Reunião planeada"), ("Identificado", "Qualificado")]


def test_lost_requires_reason_and_sets_closed_date(services, prospect):
    opp = services.crm.create(prospect.id)
    with pytest.raises(ValidationFailed, match="motivo"):
        services.crm.change_stage(opp.id, OpportunityStage.LOST)
    lost = services.crm.change_stage(opp.id, OpportunityStage.LOST, lost_reason="Sem orçamento")
    assert lost.closed_at is not None
    assert lost.lost_reason == "Sem orçamento"
    reopened = services.crm.change_stage(opp.id, OpportunityStage.QUALIFIED)
    assert reopened.closed_at is None
    assert reopened.lost_reason == ""


def test_move_through_the_pipeline(services, prospect):
    opp = services.crm.create(prospect.id)
    assert services.crm.move(opp.id, 1).stage == OpportunityStage.QUALIFIED
    assert services.crm.move(opp.id, -1).stage == OpportunityStage.IDENTIFIED
    with pytest.raises(InvalidTransition):
        services.crm.move(opp.id, -1)


def test_update_details_records_history(services, prospect):
    opp = services.crm.create(prospect.id)
    follow = today_local() + timedelta(days=3)
    services.crm.update_details(opp.id, next_action="Enviar proposta", follow_up_date=follow, notes="Nota",
                                estimated_value=2500.0)
    fields = {h.field for h in services.crm.history(opp.id)}
    assert {"next_action", "follow_up_date", "notes", "estimated_value"} <= fields
    with pytest.raises(ValidationFailed):
        services.crm.update_details(opp.id, next_action="", follow_up_date=None, notes="", estimated_value=-1)


def test_interactions_and_last_interaction(services, prospect):
    opp = services.crm.create(prospect.id)
    services.crm.add_interaction(prospect.id, kind=InteractionKind.CALL, occurred_on=today_local() - timedelta(days=2),
                                 summary="Chamada")
    services.crm.add_interaction(prospect.id, kind=InteractionKind.NOTE, occurred_on=today_local(), summary="Nota")
    row = services.crm.rows()[0]
    assert row.last_interaction == today_local()
    assert services.crm.interactions(prospect.id)[0].opportunity_id == opp.id
    assert services.crm.has_contact_history(prospect.id)


def test_notes_alone_are_not_contact_history(services, prospect):
    services.crm.add_interaction(prospect.id, kind=InteractionKind.NOTE, occurred_on=today_local(), summary="Nota")
    assert not services.crm.has_contact_history(prospect.id)


@pytest.mark.parametrize(
    ("kind", "summary", "days"),
    [("invalido", "x", 0), (InteractionKind.CALL, "   ", 0), (InteractionKind.CALL, "Futuro", -1)],
)
def test_invalid_interactions(services, prospect, kind, summary, days):
    with pytest.raises(ValidationFailed):
        services.crm.add_interaction(prospect.id, kind=kind, occurred_on=today_local() - timedelta(days=days),
                                     summary=summary)


def test_filters_search_and_overdue(services, prospect):
    opp = services.crm.create(prospect.id, follow_up_date=today_local() - timedelta(days=1))
    assert [r.id for r in services.crm.overdue()] == [opp.id]
    assert services.crm.rows(search="metalúrgica")[0].id == opp.id
    assert services.crm.rows(search="inexistente") == []
    assert services.crm.rows(stages=[OpportunityStage.WON]) == []
    services.crm.change_stage(opp.id, OpportunityStage.WON)
    assert services.crm.overdue() == []


def test_delete_opportunity_keeps_prospect_and_interactions(services, prospect):
    opp = services.crm.create(prospect.id)
    services.crm.add_interaction(prospect.id, kind=InteractionKind.CALL, occurred_on=today_local(), summary="x")
    services.crm.delete(opp.id)
    assert services.crm.rows() == []
    assert services.prospects.count() == 1
    assert len(services.crm.interactions(prospect.id)) == 1
