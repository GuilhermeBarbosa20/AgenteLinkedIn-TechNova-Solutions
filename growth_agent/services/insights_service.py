"""Análises do LinkedIn com IA: plano de publicações e interpretação do desempenho.

A IA propõe temas e explica padrões; a aplicação calcula os números (linkedin_data_service) e decide as
datas de forma determinística (melhores dias da semana segundo as estatísticas importadas).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from growth_agent.ai.engine import AIEngine, StructuredResult, TextResult
from growth_agent.ai.prompts import insights as insights_prompt
from growth_agent.constants import POST_TYPE_LABELS, PostStatus
from growth_agent.db.models import ContentPost
from growth_agent.schemas.ai_outputs import ContentPlanOutput, PlanItem
from growth_agent.services.content_service import ContentService
from growth_agent.services.errors import ValidationFailed
from growth_agent.services.linkedin_data_service import LinkedInDataService
from growth_agent.services.profile_service import ProfileService
from growth_agent.services.strategy_service import StrategyService
from growth_agent.utils.dates import today_local

MAX_PLAN_POSTS = 20


@dataclass
class ScheduledItem:
    planned_date: date
    item: PlanItem


def schedule_dates(count: int, weekdays: list[int], start: date) -> list[date]:
    """Distribui ``count`` publicações pelos dias da semana indicados, a partir de ``start`` (inclusive)."""
    if count <= 0:
        return []
    days = sorted(set(weekdays)) or [1, 3]
    dates: list[date] = []
    current = start
    while len(dates) < count:
        if current.weekday() in days:
            dates.append(current)
        current += timedelta(days=1)
    return dates


class InsightsService:
    def __init__(self, profiles: ProfileService, strategies: StrategyService, content: ContentService,
                 linkedin: LinkedInDataService, *, field_limit: int = 4000) -> None:
        self.profiles = profiles
        self.strategies = strategies
        self.content = content
        self.linkedin = linkedin
        self.field_limit = field_limit

    def generate_plan(self, engine: AIEngine, *, posts_per_week: int, weeks: int) -> StructuredResult[ContentPlanOutput]:
        if not 1 <= posts_per_week <= 7 or not 1 <= weeks <= 4:
            raise ValidationFailed("Escolhe entre 1 e 7 publicações por semana e entre 1 e 4 semanas.")
        count = min(posts_per_week * weeks, MAX_PLAN_POSTS)
        profile = ProfileService.as_context(self.profiles.require())
        pillars = self.strategies.pillars()
        request = insights_prompt.build_plan(profile, count=count, pillars=pillars,
                                             stats=self.linkedin.analysis_context(), field_limit=self.field_limit)
        result = engine.structured(request, ContentPlanOutput)
        result.data.items = result.data.items[:count]
        if not request.variables.get("stats"):
            # Sem estatísticas importadas, nenhuma sugestão pode ser «baseada nos teus dados» (correção determinística).
            for item in result.data.items:
                if item.origin == "dados":
                    item.origin = "perfil"
        return result

    def schedule(self, plan: ContentPlanOutput, *, posts_per_week: int, start: date | None = None) -> list[ScheduledItem]:
        start = start or today_local() + timedelta(days=1)
        weekdays = self.linkedin.best_weekdays(min(posts_per_week, 7))
        if posts_per_week > len(weekdays):  # completa com outros dias úteis
            weekdays += [d for d in (1, 3, 0, 2, 4, 5, 6) if d not in weekdays][: posts_per_week - len(weekdays)]
        dates = schedule_dates(len(plan.items), weekdays, start)
        return [ScheduledItem(d, item) for d, item in zip(dates, plan.items, strict=True)]

    def create_drafts(self, scheduled: list[ScheduledItem], *, provider: str, model: str,
                      prompt_version: str) -> list[ContentPost]:
        """Cria rascunhos com o esboço de cada publicação e a data planeada (o texto final é escrito depois)."""
        created = []
        for entry in scheduled:
            item = entry.item
            outline = "\n".join(filter(None, [
                f"Primeira linha sugerida: {item.hook}" if item.hook else "",
                f"Tema: {item.theme}",
                f"Objetivo: {item.objective}" if item.objective else "",
                f"Porquê: {item.reason}" if item.reason else "",
                "(Esboço do plano de publicações: gera o texto final no Criador de conteúdos.)",
            ]))
            created.append(self.content.create(
                {"title": item.theme[:150], "content": outline, "post_type": item.post_type,
                 "objective": item.objective[:150], "pillar": ""},
                status=PostStatus.DRAFT, planned_date=entry.planned_date, origin_provider=provider,
                origin_model=model, prompt_version=prompt_version,
            ))
        return created

    def analyze_performance(self, engine: AIEngine) -> TextResult:
        stats = self.linkedin.analysis_context()
        if not stats:
            raise ValidationFailed("Importa primeiro as estatísticas das tuas publicações do LinkedIn.")
        profile = ProfileService.as_context(self.profiles.require())
        return engine.text(insights_prompt.build_performance(profile, stats, field_limit=self.field_limit))

    @staticmethod
    def type_label(post_type: str) -> str:
        return POST_TYPE_LABELS.get(post_type, post_type)
