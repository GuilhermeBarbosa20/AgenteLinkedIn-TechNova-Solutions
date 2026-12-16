"""Mensagens comerciais: geração em modo demo, aprovação humana e registo de envio manual."""

from __future__ import annotations

from datetime import timedelta

import pytest

from growth_agent.constants import InteractionKind, MessageStatus, OpportunityStage
from growth_agent.schemas.inputs import MessageBrief
from growth_agent.services.errors import InvalidTransition, ValidationFailed
from growth_agent.utils.dates import today_local

INTRO = MessageBrief(message_type="intro", objective="Pedir uma primeira conversa")


def test_generate_message_in_demo_mode(services, prospect, engine):
    result = services.messages.generate(engine, prospect.id, INTRO)
    assert result.text.startswith("Olá, Ana.")
    assert "TechNova Solutions" in result.text
    assert result.origin.is_demo


def test_generated_intro_has_no_false_familiarity(services, prospect, engine):
    text = services.messages.generate(engine, prospect.id, INTRO).text
    report = services.messages.quality(prospect.id, text, char_limit=1000)
    assert not any(w.kind == "familiarity" for w in report.warnings)
    assert not any(w.kind == "numbers" for w in report.warnings)
    assert not any(w.kind == "experience" for w in report.warnings)


def test_claim_of_past_work_with_the_prospect_is_flagged(services, prospect):
    text = f"Olá. Algo que já resolvemos para a {prospect.company_name}, como bem sabe."
    report = services.messages.quality(prospect.id, text, char_limit=1000)
    assert any(w.kind == "experience" and "próprio destinatário" in w.message for w in report.warnings)


def test_alternatives(services, prospect, engine):
    assert len(services.messages.alternatives(engine, prospect.id, INTRO).data.alternatives) == 3


def test_types_requiring_history_are_blocked_without_interactions(services, prospect, engine):
    brief = MessageBrief(message_type="follow_up", objective="Retomar o contacto")
    with pytest.raises(ValidationFailed, match="contacto anterior"):
        services.messages.generate(engine, prospect.id, brief)
    services.crm.add_interaction(prospect.id, kind=InteractionKind.CALL, occurred_on=today_local(),
                                 summary="Chamada inicial")
    assert "Olá" in services.messages.generate(engine, prospect.id, brief).text


def test_objection_reply_requires_the_objection(services, prospect, engine):
    with pytest.raises(ValidationFailed, match="objeção"):
        services.messages.generate(engine, prospect.id, MessageBrief(message_type="objection_reply", objective="x y"))


def test_familiarity_warning_when_there_is_no_history(services, prospect):
    report = services.messages.quality(prospect.id, "Olá, como falámos ontem, envio a proposta.", char_limit=1000)
    assert any(w.kind == "familiarity" for w in report.warnings)


def test_approval_is_mandatory_before_copy_or_send(services, prospect):
    msg = services.messages.save_draft(prospect.id, "Olá, Ana. Texto da mensagem.", INTRO)
    assert not services.messages.can_copy(msg)
    with pytest.raises(InvalidTransition):
        services.messages.mark_sent(msg.id, sent_on=today_local())
    with pytest.raises(ValidationFailed):
        services.messages.approve(msg.id, confirmed=False)
    approved = services.messages.approve(msg.id, confirmed=True)
    assert approved.status == MessageStatus.APPROVED
    assert approved.approved_at is not None
    assert services.messages.can_copy(approved)


def test_editing_an_approved_message_requires_new_approval(services, prospect):
    msg = services.messages.save_draft(prospect.id, "Texto inicial da mensagem.", INTRO)
    services.messages.approve(msg.id, confirmed=True)
    edited = services.messages.update_content(msg.id, "Texto alterado depois de aprovado.")
    assert edited.status == MessageStatus.DRAFT
    assert edited.approved_at is None


def test_empty_message_cannot_be_saved(services, prospect):
    with pytest.raises(ValidationFailed):
        services.messages.save_draft(prospect.id, "   ", INTRO)


def test_mark_sent_creates_interaction_and_opportunity(services, prospect):
    msg = services.messages.save_draft(prospect.id, "Olá, Ana. Mensagem.", INTRO)
    services.messages.approve(msg.id, confirmed=True)
    result = services.messages.mark_sent(msg.id, sent_on=today_local())
    assert result.message.status == MessageStatus.SENT
    assert result.opportunity_created
    opp = services.crm.active_for_prospect(prospect.id)
    assert opp.stage == OpportunityStage.CONTACTED
    interactions = services.crm.interactions(prospect.id)
    assert interactions[-1].kind == InteractionKind.MESSAGE
    assert interactions[-1].message_id == msg.id


def test_mark_sent_moves_existing_opportunity_forward_only(services, prospect):
    opp = services.crm.create(prospect.id, stage=OpportunityStage.QUALIFIED)
    msg = services.messages.save_draft(prospect.id, "Mensagem 1.", INTRO)
    services.messages.approve(msg.id, confirmed=True)
    assert services.messages.mark_sent(msg.id, sent_on=today_local()).stage_changed
    services.crm.change_stage(opp.id, OpportunityStage.MEETING)
    msg2 = services.messages.save_draft(prospect.id, "Mensagem 2.", INTRO)
    services.messages.approve(msg2.id, confirmed=True)
    result = services.messages.mark_sent(msg2.id, sent_on=today_local())
    assert not result.stage_changed
    assert services.crm.get(opp.id).stage == OpportunityStage.MEETING


def test_sent_date_cannot_be_in_the_future(services, prospect):
    msg = services.messages.save_draft(prospect.id, "Mensagem.", INTRO)
    services.messages.approve(msg.id, confirmed=True)
    with pytest.raises(ValidationFailed):
        services.messages.mark_sent(msg.id, sent_on=today_local() + timedelta(days=1))
    assert services.crm.interactions(prospect.id) == []


def test_discard_and_delete(services, prospect):
    msg = services.messages.save_draft(prospect.id, "Mensagem.", INTRO)
    assert services.messages.discard(msg.id).status == MessageStatus.DISCARDED
    services.messages.delete(msg.id)
    assert services.messages.list(prospect_id=prospect.id) == []
