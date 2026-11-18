"""Prospeção B2B: potenciais clientes, importação CSV, Lead Scoring e exportação."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from growth_agent.ai.engine import AIEngine, TextResult
from growth_agent.ai.prompts import scoring as scoring_prompt
from growth_agent.constants import ACTIVE_STAGES, COMPANY_SIZE_LABELS, STAGE_LABELS
from growth_agent.db import Database
from growth_agent.db.models import ImportBatch, LeadScore, Opportunity, Prospect
from growth_agent.schemas.inputs import PROSPECT_LABELS, ProspectIn
from growth_agent.services import csv_import, scoring
from growth_agent.services.errors import NotFound, ValidationFailed, translate_validation_error
from growth_agent.services.profile_service import ProfileService
from growth_agent.services.settings_service import BusinessSettingsService
from growth_agent.utils.dates import format_date
from growth_agent.utils.text import extract_domain, normalize_company_name


@dataclass
class ProspectRow:
    id: int
    company_name: str
    sector: str
    location: str
    size_category: str | None
    size_label: str
    website: str
    contact_name: str
    contact_role: str
    needs: str
    source: str
    created_at: datetime
    score: int | None
    completeness: int | None
    qualification: str
    opportunity_stage: str | None


@dataclass
class ImportSummary:
    batch_id: int
    imported: int
    rejected: int
    duplicated: int


def _validate(data: dict[str, Any]) -> ProspectIn:
    try:
        return ProspectIn(**data)
    except ValidationError as exc:
        raise translate_validation_error(exc, PROSPECT_LABELS) from exc


class ProspectService:
    def __init__(self, db: Database, profiles: ProfileService, settings: BusinessSettingsService,
                 *, field_limit: int = 4000) -> None:
        self.db = db
        self.profiles = profiles
        self.settings = settings
        self.field_limit = field_limit

    # --- Dados base ------------------------------------------------------------------

    @staticmethod
    def _apply(prospect: Prospect, data: ProspectIn) -> None:
        values = data.model_dump()
        for key, value in values.items():
            setattr(prospect, key, value)
        prospect.normalized_name = normalize_company_name(data.company_name)
        prospect.domain = extract_domain(data.website) if data.website else None
        size = scoring.parse_company_size(data.size_raw)
        prospect.size_category = size.value if size else None

    def _find_duplicate(self, s: Session, data: ProspectIn, exclude_id: int | None = None) -> Prospect | None:
        name_key = normalize_company_name(data.company_name)
        domain = extract_domain(data.website) if data.website else None
        stmt = select(Prospect).where(Prospect.normalized_name == name_key)
        if domain:
            stmt = select(Prospect).where((Prospect.normalized_name == name_key) | (Prospect.domain == domain))
        if exclude_id is not None:
            stmt = stmt.where(Prospect.id != exclude_id)
        return s.scalars(stmt.limit(1)).first()

    def create(self, data: dict[str, Any], *, source: str = "manual") -> Prospect:
        validated = _validate(data)
        inputs = self._scoring_inputs()
        with self.db.session() as s:
            if self._find_duplicate(s, validated):
                raise ValidationFailed(f"Já existe um potencial cliente com o nome ou website de «{validated.company_name}».")
            prospect = Prospect(source=source)
            self._apply(prospect, validated)
            s.add(prospect)
            s.flush()
            self._score_in_session(s, prospect, inputs)
            return prospect

    def update(self, prospect_id: int, data: dict[str, Any]) -> Prospect:
        validated = _validate(data)
        inputs = self._scoring_inputs()
        with self.db.session() as s:
            prospect = s.get(Prospect, prospect_id)
            if prospect is None:
                raise NotFound("O potencial cliente já não existe.")
            if self._find_duplicate(s, validated, exclude_id=prospect_id):
                raise ValidationFailed("Já existe outro potencial cliente com esse nome ou website.")
            self._apply(prospect, validated)
            s.flush()
            self._score_in_session(s, prospect, inputs)
            return prospect

    def get(self, prospect_id: int) -> Prospect:
        with self.db.session() as s:
            prospect = s.get(Prospect, prospect_id)
            if prospect is None:
                raise NotFound("O potencial cliente já não existe.")
            return prospect

    def delete(self, prospect_id: int) -> None:
        with self.db.session() as s:
            prospect = s.get(Prospect, prospect_id)
            if prospect is None:
                raise NotFound("O potencial cliente já não existe.")
            s.delete(prospect)

    def count(self) -> int:
        with self.db.session() as s:
            return int(s.scalar(select(func.count(Prospect.id))) or 0)

    # --- Importação --------------------------------------------------------------------

    def existing_keys(self) -> tuple[set[str], set[str]]:
        with self.db.session() as s:
            rows = s.execute(select(Prospect.normalized_name, Prospect.domain)).all()
        return {r[0] for r in rows}, {r[1] for r in rows if r[1]}

    def preview_import(self, data: bytes, *, max_bytes: int, max_rows: int) -> csv_import.ImportPreview:
        names, domains = self.existing_keys()
        return csv_import.parse_prospects_csv(data, max_bytes=max_bytes, max_rows=max_rows,
                                              existing_names=names, existing_domains=domains)

    def commit_import(self, preview: csv_import.ImportPreview, filename: str) -> ImportSummary:
        if not preview.can_import:
            raise ValidationFailed("Não há linhas válidas para importar.")
        inputs = self._scoring_inputs()
        with self.db.session() as s:
            batch = ImportBatch(
                filename=filename[:255] or "ficheiro.csv",
                encoding=preview.encoding,
                delimiter=preview.delimiter,
                rows_total=preview.total_rows,
                rows_imported=0,
                rows_rejected=len(preview.errors),
                rows_duplicated=len(preview.duplicates),
            )
            s.add(batch)
            s.flush()
            imported = 0
            for _line, data in preview.valid:
                # Volta a verificar duplicados: os dados podem ter mudado desde a pré-visualização.
                if self._find_duplicate(s, data):
                    batch.rows_duplicated += 1
                    continue
                prospect = Prospect(source="csv", import_batch_id=batch.id)
                self._apply(prospect, data)
                s.add(prospect)
                s.flush()
                self._score_in_session(s, prospect, inputs)
                imported += 1
            batch.rows_imported = imported
            return ImportSummary(batch.id, imported, batch.rows_rejected, batch.rows_duplicated)

    def import_batches(self) -> list[ImportBatch]:
        with self.db.session() as s:
            return list(s.scalars(select(ImportBatch).order_by(ImportBatch.id.desc())))

    # --- Lead Scoring --------------------------------------------------------------------

    @staticmethod
    def facts(prospect: Prospect) -> scoring.ProspectFacts:
        return scoring.ProspectFacts(
            sector=prospect.sector,
            size_category=prospect.size_category,
            location=prospect.location,
            contact_role=prospect.contact_role,
            needs=prospect.needs,
        )

    def _scoring_inputs(self) -> tuple[scoring.ICP, dict[str, int]] | None:
        profile = self.profiles.get()
        if profile is None:
            return None
        return ProfileService.icp(profile), self.settings.weights()

    def _score_in_session(self, s: Session, prospect: Prospect,
                          inputs: tuple[scoring.ICP, dict[str, int]] | None) -> LeadScore | None:
        if inputs is None:
            return None
        icp, weights = inputs
        result = scoring.score_prospect(self.facts(prospect), icp, weights)
        score = LeadScore(prospect_id=prospect.id, total=result.total, completeness=result.completeness,
                          breakdown=result.breakdown(), weights=weights)
        s.add(score)
        s.flush()
        return score

    def rescore_all(self) -> int:
        inputs = self._scoring_inputs()
        if inputs is None:
            raise ValidationFailed("Configura primeiro o perfil empresarial para calcular pontuações.")
        with self.db.session() as s:
            prospects = list(s.scalars(select(Prospect)))
            for prospect in prospects:
                self._score_in_session(s, prospect, inputs)
            return len(prospects)

    def latest_score(self, prospect_id: int) -> LeadScore | None:
        with self.db.session() as s:
            stmt = select(LeadScore).where(LeadScore.prospect_id == prospect_id).order_by(LeadScore.id.desc()).limit(1)
            return s.scalars(stmt).first()

    def score_history(self, prospect_id: int) -> list[LeadScore]:
        with self.db.session() as s:
            stmt = select(LeadScore).where(LeadScore.prospect_id == prospect_id).order_by(LeadScore.id.desc())
            return list(s.scalars(stmt))

    @staticmethod
    def result_from_row(score: LeadScore) -> scoring.ScoreResult:
        return scoring.ScoreResult(
            total=score.total,
            completeness=score.completeness,
            criteria=[scoring.CriterionResult(**c) for c in score.breakdown],
        )

    def explain(self, prospect_id: int) -> str:
        score = self.latest_score(prospect_id)
        if score is None:
            return "Ainda não há pontuação: configura o perfil empresarial e recalcula as pontuações."
        q, p = self.settings.thresholds()
        return scoring.explain(self.result_from_row(score), q, p)

    def explain_with_ai(self, engine: AIEngine, prospect_id: int) -> TextResult:
        score = self.latest_score(prospect_id)
        if score is None:
            raise ValidationFailed("Ainda não há pontuação para explicar.")
        prospect = self.get(prospect_id)
        result = self.result_from_row(score)
        q, p = self.settings.thresholds()
        breakdown = [{**c, "status_label": scoring.STATUS_LABELS[c["status"]]} for c in score.breakdown]
        request = scoring_prompt.build_explain(
            ProfileService.as_context(self.profiles.require()), self.context(prospect), result.total,
            result.completeness, breakdown, scoring.qualification_label(result.total, q, p),
            field_limit=self.field_limit,
        )
        return engine.text(request)

    # --- Listagem e exportação ---------------------------------------------------------------

    @staticmethod
    def context(prospect: Prospect) -> dict[str, Any]:
        return {
            "company_name": prospect.company_name,
            "sector": prospect.sector,
            "location": prospect.location,
            "size_label": COMPANY_SIZE_LABELS.get(prospect.size_category or "", prospect.size_raw),
            "contact_name": prospect.contact_name,
            "contact_role": prospect.contact_role,
            "description": prospect.description,
            "needs": prospect.needs,
            "notes": prospect.notes,
            "website": prospect.website,
        }

    def rows(self, *, sectors: list[str] | None = None, sizes: list[str] | None = None, min_score: int = 0,
             search: str = "", only_qualified: bool = False) -> list[ProspectRow]:
        qualified, priority = self.settings.thresholds()
        with self.db.session() as s:
            latest = (select(LeadScore.prospect_id, func.max(LeadScore.id).label("score_id"))
                      .group_by(LeadScore.prospect_id).subquery())
            stmt = (select(Prospect, LeadScore)
                    .outerjoin(latest, latest.c.prospect_id == Prospect.id)
                    .outerjoin(LeadScore, LeadScore.id == latest.c.score_id))
            if sectors:
                stmt = stmt.where(Prospect.sector.in_(sectors))
            if sizes:
                stmt = stmt.where(Prospect.size_category.in_(sizes))
            if search.strip():
                like = f"%{search.strip()}%"
                stmt = stmt.where(Prospect.company_name.ilike(like) | Prospect.contact_name.ilike(like)
                                  | Prospect.needs.ilike(like))
            results = s.execute(stmt).all()
            opp_rows = s.execute(select(Opportunity.prospect_id, Opportunity.stage).order_by(Opportunity.id)).all()
        stages: dict[int, str] = {}
        for prospect_id, stage in opp_rows:
            if prospect_id not in stages or stage in ACTIVE_STAGES:
                stages[prospect_id] = stage
        rows: list[ProspectRow] = []
        for prospect, score in results:
            total = score.total if score else None
            if min_score and (total is None or total < min_score):
                continue
            if only_qualified and (total is None or total < qualified):
                continue
            rows.append(ProspectRow(
                id=prospect.id,
                company_name=prospect.company_name,
                sector=prospect.sector,
                location=prospect.location,
                size_category=prospect.size_category,
                size_label=COMPANY_SIZE_LABELS.get(prospect.size_category or "", prospect.size_raw or "—"),
                website=prospect.website,
                contact_name=prospect.contact_name,
                contact_role=prospect.contact_role,
                needs=prospect.needs,
                source=prospect.source,
                created_at=prospect.created_at,
                score=total,
                completeness=score.completeness if score else None,
                qualification=scoring.qualification_label(total, qualified, priority) if total is not None else "Sem pontuação",
                opportunity_stage=stages.get(prospect.id),
            ))
        rows.sort(key=lambda r: (r.score is None, -(r.score or 0), r.company_name.lower()))
        return rows

    def sectors(self) -> list[str]:
        with self.db.session() as s:
            values = s.scalars(select(Prospect.sector).where(Prospect.sector != "").distinct())
            return sorted(values)

    def export_csv(self, rows: list[ProspectRow]) -> bytes:
        headers = ["Empresa", "Setor", "Localização", "Dimensão", "Website", "Contacto", "Cargo", "Necessidades",
                   "Pontuação", "Completude (%)", "Qualificação", "Fase no CRM", "Origem", "Data de criação"]
        data = [[
            r.company_name, r.sector, r.location, r.size_label, r.website, r.contact_name, r.contact_role, r.needs,
            r.score if r.score is not None else "", r.completeness if r.completeness is not None else "",
            r.qualification, STAGE_LABELS.get(r.opportunity_stage or "", ""), r.source, format_date(r.created_at),
        ] for r in rows]
        return csv_import.build_export_csv(headers, data)
