"""Registo das chamadas à IA e avaliação dos resultados pelo utilizador (base da secção «Qualidade da IA»)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select

from growth_agent.db import Database
from growth_agent.db.models import AIGeneration
from growth_agent.services.errors import NotFound, ValidationFailed

TASK_LABELS: dict[str, str] = {
    "strategy.generate": "Estratégia",
    "content.generate": "Publicação",
    "content.alternatives": "Alternativas de publicação",
    "content.transform": "Transformação de publicação",
    "content.hashtags": "Hashtags",
    "message.generate": "Mensagem comercial",
    "message.alternatives": "Alternativas de mensagem",
    "message.transform": "Transformação de mensagem",
    "scoring.explain": "Explicação da pontuação",
    "assistant.answer": "Assistente",
}


@dataclass
class TaskQuality:
    task: str
    label: str
    provider: str
    calls: int
    failures: int
    success_rate: float
    ratings: int
    positive_rate: float | None
    avg_duration_s: float | None


class GenerationLogService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def log(self, *, task: str, provider: str, model: str, prompt_version: str, duration_ms: int, success: bool,
            error_code: str, attempts: int) -> int | None:
        with self.db.session() as s:
            row = AIGeneration(task=task, provider=provider, model=model, prompt_version=prompt_version,
                               duration_ms=duration_ms, success=success, error_code=str(error_code or ""),
                               attempts=attempts)
            s.add(row)
            s.flush()
            return row.id

    def rate(self, generation_id: int, rating: int, comment: str = "") -> None:
        if rating not in (-1, 1):
            raise ValidationFailed("A avaliação tem de ser positiva ou negativa.")
        with self.db.session() as s:
            row = s.get(AIGeneration, generation_id)
            if row is None:
                raise NotFound("A geração avaliada já não existe.")
            row.rating = rating
            row.feedback_comment = comment.strip()[:500]

    def quality_summary(self) -> list[TaskQuality]:
        with self.db.session() as s:
            rows = list(s.scalars(select(AIGeneration)))
        groups: dict[tuple[str, str], list[AIGeneration]] = {}
        for row in rows:
            groups.setdefault((row.task, row.provider), []).append(row)
        summary: list[TaskQuality] = []
        for (task, provider), items in sorted(groups.items()):
            successes = [i for i in items if i.success]
            rated = [i for i in items if i.rating is not None]
            durations = [i.duration_ms for i in successes if i.duration_ms > 0]
            summary.append(TaskQuality(
                task=task,
                label=TASK_LABELS.get(task, task),
                provider=provider,
                calls=len(items),
                failures=len(items) - len(successes),
                success_rate=round(100 * len(successes) / len(items), 1) if items else 0.0,
                ratings=len(rated),
                positive_rate=round(100 * sum(1 for i in rated if i.rating == 1) / len(rated), 1) if rated else None,
                avg_duration_s=round(sum(durations) / len(durations) / 1000, 1) if durations else None,
            ))
        return summary

    def recent_comments(self, limit: int = 10) -> list[AIGeneration]:
        with self.db.session() as s:
            stmt = (select(AIGeneration).where(AIGeneration.feedback_comment != "")
                    .order_by(AIGeneration.id.desc()).limit(limit))
            return list(s.scalars(stmt))
