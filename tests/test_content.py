"""Publicações e calendário editorial: criação, edição, estados, métricas manuais e geração (modo demo)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from growth_agent.constants import PostStatus
from growth_agent.services.content_service import validate_brief
from growth_agent.services.errors import InvalidTransition, ValidationFailed
from growth_agent.utils.dates import today_local

POST = {"title": "Publicação de teste", "content": "Conteúdo suficientemente longo para validar.",
        "post_type": "educational", "objective": "Educar o público", "pillar": "Guias práticos"}


def _approved(services, **kwargs):
    post = services.content.create(dict(POST), **kwargs)
    return services.content.change_status(post.id, PostStatus.APPROVED)


def test_create_draft(services):
    post = services.content.create(dict(POST))
    assert post.id is not None
    assert post.status == PostStatus.DRAFT
    assert post.provider == "manual"


def test_empty_content_is_rejected(services):
    with pytest.raises(ValidationFailed) as exc:
        services.content.create({**POST, "content": "   "})
    assert any("Conteúdo" in m for m in exc.value.messages)


def test_new_post_cannot_start_as_published(services):
    with pytest.raises(ValidationFailed):
        services.content.create(dict(POST), status=PostStatus.PUBLISHED)


def test_edit_post(services):
    post = services.content.create(dict(POST))
    result = services.content.update(post.id, {**POST, "title": "Novo título"})
    assert result.post.title == "Novo título"
    assert not result.returned_to_review


def test_editing_approved_post_returns_to_review(services):
    post = _approved(services)
    result = services.content.update(post.id, {**POST, "content": "Texto alterado depois da aprovação."})
    assert result.returned_to_review
    assert result.post.status == PostStatus.IN_REVIEW


def test_update_keeps_planned_date_when_not_given(services):
    planned = today_local() + timedelta(days=5)
    post = services.content.create(dict(POST), planned_date=planned)
    services.content.update(post.id, {**POST, "title": "Outro"})
    assert services.content.get(post.id).planned_date == planned


def test_invalid_transition_is_blocked(services):
    post = services.content.create(dict(POST))
    with pytest.raises(InvalidTransition):
        services.content.change_status(post.id, PostStatus.PUBLISHED)


def test_scheduling_requires_a_date(services):
    post = _approved(services)
    with pytest.raises(ValidationFailed):
        services.content.change_status(post.id, PostStatus.SCHEDULED)
    planned = today_local() + timedelta(days=2)
    scheduled = services.content.change_status(post.id, PostStatus.SCHEDULED, planned_date=planned)
    assert scheduled.status == PostStatus.SCHEDULED
    assert scheduled.planned_date == planned


def test_publishing_requires_past_date(services):
    post = _approved(services)
    with pytest.raises(ValidationFailed):
        services.content.change_status(post.id, PostStatus.PUBLISHED)
    with pytest.raises(ValidationFailed):
        services.content.change_status(post.id, PostStatus.PUBLISHED, published_date=today_local() + timedelta(days=1))
    published = services.content.change_status(post.id, PostStatus.PUBLISHED, published_date=today_local(),
                                               published_url="https://www.linkedin.com/feed/update/exemplo")
    assert published.status == PostStatus.PUBLISHED
    assert published.published_date == today_local()


def test_published_posts_cannot_be_edited(services):
    post = _approved(services)
    services.content.change_status(post.id, PostStatus.PUBLISHED, published_date=today_local())
    with pytest.raises(InvalidTransition):
        services.content.update(post.id, dict(POST))


def test_archive_and_restore(services):
    post = services.content.create(dict(POST))
    services.content.change_status(post.id, PostStatus.ARCHIVED)
    assert services.content.allowed_transitions(PostStatus.ARCHIVED) == [PostStatus.DRAFT]
    restored = services.content.change_status(post.id, PostStatus.DRAFT)
    assert restored.status == PostStatus.DRAFT


def test_delete_post(services):
    post = services.content.create(dict(POST))
    services.content.delete(post.id)
    assert services.content.list() == []


def test_filters_upcoming_and_overdue(services, db):
    today = today_local()
    services.content.create({**POST, "title": "Futura"}, planned_date=today + timedelta(days=3))
    old = _approved(services)
    services.content.change_status(old.id, PostStatus.SCHEDULED, planned_date=today + timedelta(days=1))
    with db.session() as s:  # simula uma publicação planeada cuja data já passou
        from growth_agent.db.models import ContentPost

        s.get(ContentPost, old.id).planned_date = today - timedelta(days=2)
    assert [p.title for p in services.content.upcoming()] == ["Futura"]
    assert [p.id for p in services.content.overdue()] == [old.id]
    assert len(services.content.list(statuses=[PostStatus.DRAFT])) == 1
    assert len(services.content.list(search="futura")) == 1


def test_manual_metrics_only_for_published_posts(services):
    post = _approved(services)
    with pytest.raises(InvalidTransition):
        services.content.add_metric(post.id, recorded_on=today_local(), impressions=10, reactions=1, comments=0)
    services.content.change_status(post.id, PostStatus.PUBLISHED, published_date=today_local())
    with pytest.raises(ValidationFailed):
        services.content.add_metric(post.id, recorded_on=today_local(), impressions=-1, reactions=0, comments=0)
    services.content.add_metric(post.id, recorded_on=today_local(), impressions=500, reactions=20, comments=3)
    assert services.content.metrics(post.id)[0].impressions == 500


def test_generation_in_demo_mode(services, profile, engine):
    brief = validate_brief({"topic": "Automatização de relatórios", "objective": "Educar o público",
                            "post_type": "educational", "length": "medium", "keywords": "automatização, PME"})
    result = services.content.generate(engine, brief)
    assert "Automatização de relatórios" in result.text
    assert result.origin.provider == "demo"
    assert "não foi executada IA" in result.origin.label

    alternatives = services.content.alternatives(engine, brief)
    assert len(alternatives.data.alternatives) == 3

    for operation in ("rewrite", "tone", "shorten", "expand", "improve_cta"):
        transformed = services.content.transform(engine, result.text, operation, tone="Direto")
        assert transformed.text.strip()

    tags = services.content.hashtags(engine, result.text, brief.keywords, 3)
    assert 1 <= len(tags.data.hashtags) <= 3
    assert all(tag.startswith("#") for tag in tags.data.hashtags)


def test_carousel_post_is_structured(services, profile, engine):
    brief = validate_brief({"topic": "Digitalização", "objective": "Educar o público", "post_type": "carousel"})
    text = services.content.generate(engine, brief).text
    assert text.count("Diapositivo") >= 6


def test_brief_validation(services):
    with pytest.raises(ValidationFailed) as exc:
        validate_brief({"topic": "", "objective": "Educar o público"})
    assert any("Tema" in m for m in exc.value.messages)


def test_transform_empty_text_is_rejected(services, profile, engine):
    with pytest.raises(ValidationFailed):
        services.content.transform(engine, "   ", "shorten")
