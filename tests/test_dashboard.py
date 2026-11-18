"""Métricas do dashboard verificadas contra as definições documentadas."""

from __future__ import annotations

from datetime import timedelta

from growth_agent.constants import InteractionKind, OpportunityStage, PostStatus
from growth_agent.db.models import ContentPost, Prospect
from growth_agent.schemas.inputs import MessageBrief
from growth_agent.utils.dates import local_midnight_utc, today_local
from tests.conftest import PROSPECT_DATA

POST = {"title": "Publicação", "content": "Conteúdo válido para o teste.", "post_type": "tip"}


def test_empty_dashboard(services):
    assert services.dashboard.is_empty()
    m = services.dashboard.metrics(30)
    assert (m.posts_created, m.prospects_imported, m.opportunities_active, m.win_rate) == (0, 0, 0, None)
    assert services.dashboard.manual_linkedin_metrics() is None


def test_metrics_follow_definitions(services, profile, db):
    today = today_local()
    # Publicações: uma recente, uma antiga (fora dos 30 dias), uma planeada no futuro
    recent = services.content.create(dict(POST))
    old = services.content.create(dict(POST))
    scheduled = services.content.create(dict(POST))
    services.content.change_status(scheduled.id, PostStatus.APPROVED)
    services.content.change_status(scheduled.id, PostStatus.SCHEDULED, planned_date=today + timedelta(days=2))
    with db.session() as s:
        s.get(ContentPost, old.id).created_at = local_midnight_utc(today - timedelta(days=45))

    # Potenciais clientes: um qualificado (100) e um não qualificado
    good = services.prospects.create(dict(PROSPECT_DATA))
    weak = services.prospects.create({"company_name": "Fraca Lda.", "sector": "Saúde", "location": "Faro"})
    with db.session() as s:
        s.get(Prospect, weak.id).created_at = local_midnight_utc(today - timedelta(days=60))

    # Mensagens: uma enviada, uma descartada
    brief = MessageBrief(message_type="intro", objective="Pedir uma primeira conversa")
    sent = services.messages.save_draft(good.id, "Mensagem enviada.", brief)
    services.messages.approve(sent.id, confirmed=True)
    services.messages.mark_sent(sent.id, sent_on=today)
    discarded = services.messages.save_draft(good.id, "Mensagem descartada.", brief)
    services.messages.discard(discarded.id)

    # CRM: oportunidade ativa com valor + reunião; outra ganha; interação de reunião antiga
    services.crm.update_details(services.crm.active_for_prospect(good.id).id, next_action="", follow_up_date=None,
                                notes="", estimated_value=5000.0)
    services.crm.add_interaction(good.id, kind=InteractionKind.MEETING, occurred_on=today - timedelta(days=3),
                                 summary="Reunião")
    services.crm.add_interaction(good.id, kind=InteractionKind.MEETING, occurred_on=today - timedelta(days=40),
                                 summary="Reunião antiga")
    won = services.crm.create(weak.id)
    services.crm.change_stage(won.id, OpportunityStage.WON)

    m = services.dashboard.metrics(30)
    assert m.posts_created == 2            # a antiga fica fora do período
    assert m.posts_scheduled == 1
    assert m.prospects_imported == 1       # o criado há 60 dias fica fora
    assert m.prospects_qualified == 1      # pontuação ≥ 60 (independente do período)
    assert m.messages_prepared == 1        # exclui descartadas
    assert m.messages_sent == 1
    assert m.opportunities_active == 1
    assert m.meetings == 1                 # a reunião de há 40 dias fica fora
    assert m.opportunities_won == 1
    assert m.win_rate == 100.0
    assert m.pipeline_value == 5000.0
    assert m.stage_distribution[OpportunityStage.CONTACTED.value] == 1
    assert m.stage_distribution[OpportunityStage.WON.value] == 1

    total = services.dashboard.metrics(None)
    assert total.posts_created == 3
    assert total.prospects_imported == 2
    assert total.meetings == 2
    assert recent.id  # evita aviso de variável não usada


def test_weekly_activity(services, profile, db):
    today = today_local()
    services.content.create(dict(POST))
    p = services.prospects.create(dict(PROSPECT_DATA))
    services.crm.add_interaction(p.id, kind=InteractionKind.CALL, occurred_on=today - timedelta(days=14), summary="x")
    services.crm.add_interaction(p.id, kind=InteractionKind.NOTE, occurred_on=today, summary="nota não conta")
    weeks = services.dashboard.weekly_activity(8)
    assert len(weeks) == 8
    assert weeks[-1].posts_created == 1
    assert weeks[-1].interactions == 0
    assert sum(w.interactions for w in weeks) == 1


def test_manual_linkedin_metrics_use_latest_record(services):
    post = services.content.create(dict(POST))
    services.content.change_status(post.id, PostStatus.APPROVED)
    services.content.change_status(post.id, PostStatus.PUBLISHED, published_date=today_local())
    services.content.add_metric(post.id, recorded_on=today_local() - timedelta(days=1), impressions=100, reactions=1,
                                comments=0)
    services.content.add_metric(post.id, recorded_on=today_local(), impressions=300, reactions=5, comments=2)
    manual = services.dashboard.manual_linkedin_metrics()
    assert (manual.posts_with_metrics, manual.impressions, manual.reactions, manual.comments) == (1, 300, 5, 2)


def test_score_distribution(services, prospect):
    assert services.dashboard.score_distribution()["80–100"] == 1
