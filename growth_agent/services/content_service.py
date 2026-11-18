"""Criador de conteúdos e calendário editorial (o calendário é uma vista das publicações com data)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from pydantic import ValidationError
from sqlalchemy import select

from growth_agent.ai.engine import AIEngine, StructuredResult, TextResult
from growth_agent.ai.prompts import content as content_prompt
from growth_agent.constants import POST_STATUS_LABELS, POST_TRANSITIONS, PostStatus
from growth_agent.db import Database
from growth_agent.db.models import ContentPost, PostMetric
from growth_agent.schemas.ai_outputs import HashtagSuggestions, TextAlternatives
from growth_agent.schemas.inputs import BRIEF_LABELS, POST_LABELS, ContentBrief, PostIn
from growth_agent.services.errors import (
    InvalidTransition,
    NotFound,
    ValidationFailed,
    translate_validation_error,
)
from growth_agent.services.profile_service import ProfileService
from growth_agent.services.quality_checks import QualityReport, check_post
from growth_agent.utils.dates import today_local

KEEP = object()  # sentinela: manter o valor atual


@dataclass
class PostUpdateResult:
    post: ContentPost
    returned_to_review: bool = False


def validate_brief(data: dict) -> ContentBrief:
    try:
        return ContentBrief(**data)
    except ValidationError as exc:
        raise translate_validation_error(exc, BRIEF_LABELS) from exc


def _validate_post(data: dict) -> PostIn:
    try:
        return PostIn(**data)
    except ValidationError as exc:
        raise translate_validation_error(exc, POST_LABELS) from exc


class ContentService:
    def __init__(self, db: Database, profiles: ProfileService, *, field_limit: int = 4000) -> None:
        self.db = db
        self.profiles = profiles
        self.field_limit = field_limit

    # --- Geração (IA) -----------------------------------------------------------

    def _context(self) -> dict:
        return ProfileService.as_context(self.profiles.require())

    def generate(self, engine: AIEngine, brief: ContentBrief) -> TextResult:
        request = content_prompt.build_generate(self._context(), brief.model_dump(mode="json"),
                                                field_limit=self.field_limit)
        return engine.text(request)

    def alternatives(self, engine: AIEngine, brief: ContentBrief) -> StructuredResult[TextAlternatives]:
        request = content_prompt.build_alternatives(self._context(), brief.model_dump(mode="json"),
                                                    field_limit=self.field_limit)
        return engine.structured(request, TextAlternatives)

    def transform(self, engine: AIEngine, text: str, operation: str, *, tone: str = "") -> TextResult:
        if not text.strip():
            raise ValidationFailed("Não há texto para transformar.")
        request = content_prompt.build_transform(self._context(), text, operation, tone=tone,
                                                 field_limit=self.field_limit)
        return engine.text(request)

    def hashtags(self, engine: AIEngine, text: str, keywords: str, max_hashtags: int) -> StructuredResult[HashtagSuggestions]:
        if not text.strip():
            raise ValidationFailed("Gera ou escreve primeiro o texto da publicação.")
        request = content_prompt.build_hashtags(self._context(), text, keywords, max_hashtags,
                                                field_limit=self.field_limit)
        return engine.structured(request, HashtagSuggestions)

    def quality(self, text: str, brief: ContentBrief | None, *, char_limit: int, max_hashtags: int) -> QualityReport:
        profile = self.profiles.get()
        parts = [brief.model_dump_json() if brief else ""]
        if profile is not None:
            parts.extend(str(v) for v in ProfileService.as_context(profile).values())
        return check_post(text, context="\n".join(parts), char_limit=char_limit, max_hashtags=max_hashtags)

    # --- Publicações ------------------------------------------------------------

    def create(self, data: dict, *, status: PostStatus = PostStatus.DRAFT, planned_date: date | None = None,
               origin_provider: str = "manual", origin_model: str = "", prompt_version: str = "") -> ContentPost:
        validated = _validate_post(data)
        if status not in (PostStatus.DRAFT, PostStatus.IN_REVIEW):
            raise ValidationFailed("Uma publicação nova começa como rascunho ou em revisão.")
        with self.db.session() as s:
            post = ContentPost(
                **validated.model_dump(mode="json"),
                status=status,
                planned_date=planned_date,
                provider=origin_provider,
                model=origin_model,
                prompt_version=prompt_version,
            )
            s.add(post)
            s.flush()
            return post

    def get(self, post_id: int) -> ContentPost:
        with self.db.session() as s:
            post = s.get(ContentPost, post_id)
            if post is None:
                raise NotFound("A publicação já não existe.")
            return post

    def update(self, post_id: int, data: dict, *, planned_date: date | None | object = KEEP) -> PostUpdateResult:
        """Edita a publicação. Alterar o conteúdo de uma publicação aprovada devolve-a para revisão."""
        validated = _validate_post(data)
        with self.db.session() as s:
            post = s.get(ContentPost, post_id)
            if post is None:
                raise NotFound("A publicação já não existe.")
            if post.status in (PostStatus.PUBLISHED, PostStatus.ARCHIVED):
                raise InvalidTransition("Publicações publicadas ou arquivadas não podem ser editadas. "
                                        "Restaura a publicação para rascunho se precisares de a alterar.")
            returned = False
            if validated.content.strip() != post.content.strip() and post.status in (PostStatus.APPROVED,
                                                                                       PostStatus.SCHEDULED):
                post.status = PostStatus.IN_REVIEW
                returned = True
            for key, value in validated.model_dump(mode="json").items():
                setattr(post, key, value)
            if planned_date is not KEEP:
                if post.status == PostStatus.SCHEDULED and planned_date is None:
                    raise ValidationFailed("Uma publicação planeada tem de ter data.")
                post.planned_date = planned_date  # type: ignore[assignment]
            s.flush()
            return PostUpdateResult(post, returned)

    def reschedule(self, post_id: int, planned_date: date | None) -> ContentPost:
        with self.db.session() as s:
            post = s.get(ContentPost, post_id)
            if post is None:
                raise NotFound("A publicação já não existe.")
            if post.status == PostStatus.SCHEDULED and planned_date is None:
                raise ValidationFailed("Uma publicação planeada tem de ter data. Muda primeiro o estado.")
            post.planned_date = planned_date
            return post

    @staticmethod
    def allowed_transitions(status: str) -> list[str]:
        order = list(PostStatus)
        return sorted(POST_TRANSITIONS.get(status, set()), key=order.index)

    def change_status(self, post_id: int, new_status: str, *, planned_date: date | None = None,
                      published_date: date | None = None, published_url: str = "") -> ContentPost:
        with self.db.session() as s:
            post = s.get(ContentPost, post_id)
            if post is None:
                raise NotFound("A publicação já não existe.")
            current = post.status
            if new_status not in POST_TRANSITIONS.get(current, set()):
                raise InvalidTransition(
                    f"Não é possível passar de «{POST_STATUS_LABELS[current]}» para "
                    f"«{POST_STATUS_LABELS.get(new_status, new_status)}»."
                )
            if new_status == PostStatus.SCHEDULED:
                date_to_use = planned_date or post.planned_date
                if date_to_use is None:
                    raise ValidationFailed("Indica a data planeada antes de marcar a publicação como «Planeada».")
                post.planned_date = date_to_use
            if new_status == PostStatus.PUBLISHED:
                if published_date is None:
                    raise ValidationFailed("Indica a data em que a publicação foi feita no LinkedIn.")
                if published_date > today_local():
                    raise ValidationFailed("A data de publicação não pode ser no futuro.")
                post.published_date = published_date
                post.published_url = published_url.strip()[:300]
            # Ao arquivar uma publicação publicada, a data de publicação mantém-se para o histórico.
            if current == PostStatus.ARCHIVED and new_status == PostStatus.DRAFT:
                post.published_date = None
                post.published_url = ""
            post.status = new_status
            s.flush()
            return post

    def delete(self, post_id: int) -> None:
        with self.db.session() as s:
            post = s.get(ContentPost, post_id)
            if post is None:
                raise NotFound("A publicação já não existe.")
            s.delete(post)

    def list(self, *, statuses: list[str] | None = None, search: str = "") -> list[ContentPost]:
        with self.db.session() as s:
            stmt = select(ContentPost)
            if statuses:
                stmt = stmt.where(ContentPost.status.in_(statuses))
            if search.strip():
                like = f"%{search.strip()}%"
                stmt = stmt.where(ContentPost.title.ilike(like) | ContentPost.content.ilike(like))
            stmt = stmt.order_by(ContentPost.planned_date.is_(None), ContentPost.planned_date, ContentPost.id.desc())
            return list(s.scalars(stmt))

    def in_range(self, start: date, end: date) -> list[ContentPost]:
        with self.db.session() as s:
            stmt = (select(ContentPost)
                    .where(ContentPost.planned_date >= start, ContentPost.planned_date <= end,
                           ContentPost.status != PostStatus.ARCHIVED)
                    .order_by(ContentPost.planned_date))
            return list(s.scalars(stmt))

    def upcoming(self, today: date | None = None, limit: int = 20) -> list[ContentPost]:
        today = today or today_local()
        with self.db.session() as s:
            stmt = (select(ContentPost)
                    .where(ContentPost.planned_date >= today,
                           ContentPost.status.notin_([PostStatus.ARCHIVED, PostStatus.PUBLISHED]))
                    .order_by(ContentPost.planned_date).limit(limit))
            return list(s.scalars(stmt))

    def overdue(self, today: date | None = None) -> list[ContentPost]:
        """Publicações planeadas cuja data já passou sem terem sido marcadas como publicadas."""
        today = today or today_local()
        with self.db.session() as s:
            stmt = select(ContentPost).where(ContentPost.status == PostStatus.SCHEDULED, ContentPost.planned_date < today)
            return list(s.scalars(stmt.order_by(ContentPost.planned_date)))

    def history(self) -> list[ContentPost]:
        with self.db.session() as s:
            stmt = (select(ContentPost)
                    .where(ContentPost.status.in_([PostStatus.PUBLISHED, PostStatus.ARCHIVED]))
                    .order_by(ContentPost.published_date.desc().nulls_last(), ContentPost.updated_at.desc()))
            return list(s.scalars(stmt))

    # --- Métricas manuais ----------------------------------------------------------

    def add_metric(self, post_id: int, *, recorded_on: date, impressions: int, reactions: int, comments: int) -> PostMetric:
        if min(impressions, reactions, comments) < 0:
            raise ValidationFailed("As métricas não podem ser negativas.")
        if recorded_on > today_local():
            raise ValidationFailed("A data do registo não pode ser no futuro.")
        with self.db.session() as s:
            post = s.get(ContentPost, post_id)
            if post is None:
                raise NotFound("A publicação já não existe.")
            if post.status != PostStatus.PUBLISHED:
                raise InvalidTransition("Só é possível registar métricas de publicações marcadas como publicadas.")
            metric = PostMetric(post_id=post_id, recorded_on=recorded_on, impressions=int(impressions),
                                reactions=int(reactions), comments=int(comments))
            s.add(metric)
            s.flush()
            return metric

    def metrics(self, post_id: int) -> list[PostMetric]:
        with self.db.session() as s:
            stmt = select(PostMetric).where(PostMetric.post_id == post_id).order_by(PostMetric.recorded_on.desc())
            return list(s.scalars(stmt))
