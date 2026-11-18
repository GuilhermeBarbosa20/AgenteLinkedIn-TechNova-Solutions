"""Métricas do dashboard, calculadas exclusivamente a partir dos dados guardados.

As definições estão documentadas em ARCHITECTURE.md e são verificadas em tests/test_dashboard.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import func, select

from growth_agent.constants import (
    ACTIVE_STAGES,
    STAGE_ORDER,
    InteractionKind,
    MessageStatus,
    OpportunityStage,
    PostStatus,
)
from growth_agent.db import Database
from growth_agent.db.models import (
    CommercialMessage,
    ContentPost,
    Interaction,
    LeadScore,
    Opportunity,
    PostMetric,
    Prospect,
)
from growth_agent.services.settings_service import BusinessSettingsService
from growth_agent.utils.dates import local_date, local_midnight_utc, today_local, week_start


@dataclass
class DashboardMetrics:
    period_days: int | None
    posts_created: int
    posts_scheduled: int
    prospects_imported: int
    prospects_qualified: int
    messages_prepared: int
    messages_sent: int
    opportunities_active: int
    meetings: int
    opportunities_won: int
    opportunities_lost: int
    win_rate: float | None
    pipeline_value: float
    stage_distribution: dict[str, int] = field(default_factory=dict)


@dataclass
class WeeklyActivity:
    week: date
    posts_created: int
    messages_sent: int
    interactions: int


@dataclass
class ManualLinkedInMetrics:
    posts_with_metrics: int
    impressions: int
    reactions: int
    comments: int


class DashboardService:
    def __init__(self, db: Database, settings: BusinessSettingsService) -> None:
        self.db = db
        self.settings = settings

    @staticmethod
    def _since(period_days: int | None, today: date) -> datetime | None:
        if period_days is None:
            return None
        return local_midnight_utc(today - timedelta(days=period_days - 1))

    def metrics(self, period_days: int | None = 30, today: date | None = None) -> DashboardMetrics:
        today = today or today_local()
        since = self._since(period_days, today)
        since_date = today - timedelta(days=period_days - 1) if period_days else None
        qualified_threshold, _ = self.settings.thresholds()
        with self.db.session() as s:
            def count(stmt) -> int:  # noqa: ANN001
                return int(s.scalar(stmt) or 0)

            posts_created = select(func.count(ContentPost.id))
            if since is not None:
                posts_created = posts_created.where(ContentPost.created_at >= since)
            scheduled = select(func.count(ContentPost.id)).where(
                ContentPost.status == PostStatus.SCHEDULED, ContentPost.planned_date >= today)

            prospects = select(func.count(Prospect.id))
            if since is not None:
                prospects = prospects.where(Prospect.created_at >= since)

            latest = select(func.max(LeadScore.id)).group_by(LeadScore.prospect_id)
            qualified = select(func.count(LeadScore.id)).where(
                LeadScore.id.in_(latest), LeadScore.total >= qualified_threshold)

            messages = select(func.count(CommercialMessage.id)).where(
                CommercialMessage.status != MessageStatus.DISCARDED)
            if since is not None:
                messages = messages.where(CommercialMessage.created_at >= since)
            sent = select(func.count(CommercialMessage.id)).where(CommercialMessage.status == MessageStatus.SENT)
            if since_date is not None:
                sent = sent.where(CommercialMessage.sent_on >= since_date)

            active = select(func.count(Opportunity.id)).where(Opportunity.stage.in_(ACTIVE_STAGES))
            meetings = select(func.count(Interaction.id)).where(Interaction.kind == InteractionKind.MEETING)
            if since_date is not None:
                meetings = meetings.where(Interaction.occurred_on >= since_date)

            won = select(func.count(Opportunity.id)).where(Opportunity.stage == OpportunityStage.WON)
            lost = select(func.count(Opportunity.id)).where(Opportunity.stage == OpportunityStage.LOST)
            if since is not None:
                won = won.where(Opportunity.closed_at >= since)
                lost = lost.where(Opportunity.closed_at >= since)

            pipeline = select(func.coalesce(func.sum(Opportunity.estimated_value), 0.0)).where(
                Opportunity.stage.in_(ACTIVE_STAGES))
            distribution_rows = s.execute(
                select(Opportunity.stage, func.count(Opportunity.id)).group_by(Opportunity.stage)).all()

            won_count, lost_count = count(won), count(lost)
            distribution = {stage.value: 0 for stage in STAGE_ORDER}
            for stage, total in distribution_rows:
                distribution[stage] = int(total)
            return DashboardMetrics(
                period_days=period_days,
                posts_created=count(posts_created),
                posts_scheduled=count(scheduled),
                prospects_imported=count(prospects),
                prospects_qualified=count(qualified),
                messages_prepared=count(messages),
                messages_sent=count(sent),
                opportunities_active=count(active),
                meetings=count(meetings),
                opportunities_won=won_count,
                opportunities_lost=lost_count,
                win_rate=round(100 * won_count / (won_count + lost_count), 1) if (won_count + lost_count) else None,
                pipeline_value=float(s.scalar(pipeline) or 0.0),
                stage_distribution=distribution,
            )

    def weekly_activity(self, weeks: int = 8, today: date | None = None) -> list[WeeklyActivity]:
        today = today or today_local()
        first_week = week_start(today) - timedelta(weeks=weeks - 1)
        buckets = {first_week + timedelta(weeks=i): [0, 0, 0] for i in range(weeks)}
        since = local_midnight_utc(first_week)
        with self.db.session() as s:
            post_dates = s.scalars(select(ContentPost.created_at).where(ContentPost.created_at >= since))
            for created in post_dates:
                key = week_start(local_date(created))
                if key in buckets:
                    buckets[key][0] += 1
            sent_dates = s.scalars(select(CommercialMessage.sent_on).where(
                CommercialMessage.status == MessageStatus.SENT, CommercialMessage.sent_on >= first_week))
            for sent_on in sent_dates:
                key = week_start(sent_on)
                if key in buckets:
                    buckets[key][1] += 1
            interaction_dates = s.scalars(select(Interaction.occurred_on).where(
                Interaction.occurred_on >= first_week, Interaction.kind != InteractionKind.NOTE))
            for occurred in interaction_dates:
                key = week_start(occurred)
                if key in buckets:
                    buckets[key][2] += 1
        return [WeeklyActivity(week, *values) for week, values in sorted(buckets.items())]

    def score_distribution(self) -> dict[str, int]:
        buckets = {"0–39": 0, "40–59": 0, "60–79": 0, "80–100": 0}
        with self.db.session() as s:
            latest = select(func.max(LeadScore.id)).group_by(LeadScore.prospect_id)
            for total in s.scalars(select(LeadScore.total).where(LeadScore.id.in_(latest))):
                if total < 40:
                    buckets["0–39"] += 1
                elif total < 60:
                    buckets["40–59"] += 1
                elif total < 80:
                    buckets["60–79"] += 1
                else:
                    buckets["80–100"] += 1
        return buckets

    def manual_linkedin_metrics(self) -> ManualLinkedInMetrics | None:
        """Soma do registo mais recente de cada publicação (métricas introduzidas manualmente)."""
        with self.db.session() as s:
            latest = select(func.max(PostMetric.id)).group_by(PostMetric.post_id)
            rows = list(s.scalars(select(PostMetric).where(PostMetric.id.in_(latest))))
        if not rows:
            return None
        return ManualLinkedInMetrics(
            posts_with_metrics=len(rows),
            impressions=sum(r.impressions for r in rows),
            reactions=sum(r.reactions for r in rows),
            comments=sum(r.comments for r in rows),
        )

    def is_empty(self) -> bool:
        with self.db.session() as s:
            return not any(
                s.scalar(select(func.count(model.id))) for model in (ContentPost, Prospect, Opportunity)
            )
