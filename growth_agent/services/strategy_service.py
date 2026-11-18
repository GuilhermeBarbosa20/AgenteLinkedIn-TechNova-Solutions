"""Estratégia de marketing: geração com IA, versões e estratégia ativa."""

from __future__ import annotations

from sqlalchemy import func, select, update

from growth_agent.ai.engine import AIEngine, StructuredResult
from growth_agent.ai.prompts import strategy as strategy_prompt
from growth_agent.db import Database
from growth_agent.db.models import MarketingStrategy
from growth_agent.schemas.ai_outputs import MarketingStrategyOutput
from growth_agent.services.errors import NotFound
from growth_agent.services.profile_service import ProfileService
from growth_agent.services.quality_checks import QualityReport, check_strategy


class StrategyService:
    def __init__(self, db: Database, profiles: ProfileService, field_limit: int = 4000) -> None:
        self.db = db
        self.profiles = profiles
        self.field_limit = field_limit

    def generate(self, engine: AIEngine) -> StructuredResult[MarketingStrategyOutput]:
        profile = self.profiles.require()
        request = strategy_prompt.build(ProfileService.as_context(profile), field_limit=self.field_limit)
        return engine.structured(request, MarketingStrategyOutput)

    def save(self, result: StructuredResult[MarketingStrategyOutput], *, activate: bool = True) -> MarketingStrategy:
        profile = self.profiles.require()
        with self.db.session() as s:
            last = s.scalar(select(func.max(MarketingStrategy.version)).where(MarketingStrategy.profile_id == profile.id))
            if activate:
                s.execute(update(MarketingStrategy).where(MarketingStrategy.profile_id == profile.id).values(is_active=False))
            row = MarketingStrategy(
                profile_id=profile.id,
                version=(last or 0) + 1,
                is_active=activate,
                content=result.data.model_dump(mode="json"),
                provider=result.origin.provider,
                model=result.origin.model,
                prompt_version=result.origin.prompt_version,
            )
            s.add(row)
            s.flush()
            return row

    def versions(self) -> list[MarketingStrategy]:
        with self.db.session() as s:
            return list(s.scalars(select(MarketingStrategy).order_by(MarketingStrategy.version.desc())))

    def active(self) -> MarketingStrategy | None:
        with self.db.session() as s:
            return s.scalars(select(MarketingStrategy).where(MarketingStrategy.is_active.is_(True)).limit(1)).first()

    def activate(self, strategy_id: int) -> None:
        with self.db.session() as s:
            row = s.get(MarketingStrategy, strategy_id)
            if row is None:
                raise NotFound("A versão da estratégia já não existe.")
            s.execute(update(MarketingStrategy).where(MarketingStrategy.profile_id == row.profile_id).values(is_active=False))
            row.is_active = True

    def delete(self, strategy_id: int) -> None:
        with self.db.session() as s:
            row = s.get(MarketingStrategy, strategy_id)
            if row is None:
                raise NotFound("A versão da estratégia já não existe.")
            s.delete(row)

    def quality(self, data: MarketingStrategyOutput) -> QualityReport:
        profile = self.profiles.get()
        context = "\n".join(str(v) for v in ProfileService.as_context(profile).values()) if profile else ""
        parts = []
        for value in data.model_dump().values():
            items = value if isinstance(value, list) else [value]
            for item in items:
                parts.append(" ".join(item.values()) if isinstance(item, dict) else str(item))
        return check_strategy("\n".join(parts), context=context)

    @staticmethod
    def parse(row: MarketingStrategy) -> MarketingStrategyOutput:
        return MarketingStrategyOutput.model_validate(row.content)

    def pillars(self) -> list[str]:
        row = self.active()
        if row is None:
            return []
        return [p.title for p in self.parse(row).editorial_pillars]

    def themes(self) -> list[str]:
        row = self.active()
        if row is None:
            return []
        return [t.title for t in self.parse(row).content_themes]
