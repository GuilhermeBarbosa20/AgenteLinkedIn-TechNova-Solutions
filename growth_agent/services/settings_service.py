"""Configuração do negócio guardada em cada base de dados (pesos e limiares do Lead Scoring)."""

from __future__ import annotations

from sqlalchemy import select

from growth_agent.constants import (
    DEFAULT_PRIORITY_THRESHOLD,
    DEFAULT_QUALIFIED_THRESHOLD,
    DEFAULT_SCORING_WEIGHTS,
)
from growth_agent.db import Database
from growth_agent.db.models import ApplicationSetting
from growth_agent.services.scoring import validate_thresholds, validate_weights

KEY_WEIGHTS = "scoring_weights"
KEY_THRESHOLDS = "scoring_thresholds"


class BusinessSettingsService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def _get(self, key: str) -> dict | None:
        with self.db.session() as s:
            row = s.get(ApplicationSetting, key)
            return dict(row.value) if row else None

    def _set(self, key: str, value: dict) -> None:
        with self.db.session() as s:
            row = s.get(ApplicationSetting, key)
            if row is None:
                s.add(ApplicationSetting(key=key, value=value))
            else:
                row.value = value

    def weights(self) -> dict[str, int]:
        stored = self._get(KEY_WEIGHTS)
        if not stored:
            return dict(DEFAULT_SCORING_WEIGHTS)
        try:
            return validate_weights(stored)
        except Exception:  # valores danificados: usa os valores por defeito
            return dict(DEFAULT_SCORING_WEIGHTS)

    def set_weights(self, weights: dict[str, int]) -> dict[str, int]:
        clean = validate_weights(weights)
        self._set(KEY_WEIGHTS, clean)
        return clean

    def thresholds(self) -> tuple[int, int]:
        stored = self._get(KEY_THRESHOLDS)
        if not stored:
            return DEFAULT_QUALIFIED_THRESHOLD, DEFAULT_PRIORITY_THRESHOLD
        try:
            return validate_thresholds(int(stored["qualified"]), int(stored["priority"]))
        except Exception:
            return DEFAULT_QUALIFIED_THRESHOLD, DEFAULT_PRIORITY_THRESHOLD

    def set_thresholds(self, qualified: int, priority: int) -> tuple[int, int]:
        q, p = validate_thresholds(qualified, priority)
        self._set(KEY_THRESHOLDS, {"qualified": q, "priority": p})
        return q, p

    def all_keys(self) -> list[str]:
        with self.db.session() as s:
            return list(s.scalars(select(ApplicationSetting.key)))
