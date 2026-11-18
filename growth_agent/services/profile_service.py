"""Perfil (empresa ou pessoal): criação, edição, completude e contexto partilhado com os restantes módulos."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError
from sqlalchemy import select

from growth_agent.constants import COMPANY_SIZE_LABELS
from growth_agent.db import Database
from growth_agent.db.models import CompanyProfile
from growth_agent.schemas.inputs import PROFILE_LABELS, CompanyProfileIn, profile_labels
from growth_agent.services.errors import NotFound, translate_validation_error
from growth_agent.services.scoring import ICP
from growth_agent.utils.text import split_list

PROFILE_FIELDS = list(PROFILE_LABELS)
_EXTRA_FIELDS = {"profile_type", "headline", "skills"}
COMPANY_COMPLETENESS_FIELDS = [f for f in PROFILE_FIELDS if f not in _EXTRA_FIELDS]
PERSON_COMPLETENESS_FIELDS = ["headline", "skills", *COMPANY_COMPLETENESS_FIELDS]


class ProfileService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get(self) -> CompanyProfile | None:
        with self.db.session() as s:
            return s.scalars(select(CompanyProfile).order_by(CompanyProfile.id).limit(1)).first()

    def require(self) -> CompanyProfile:
        profile = self.get()
        if profile is None:
            raise NotFound("Configura primeiro o perfil.")
        return profile

    def save(self, data: dict[str, Any]) -> CompanyProfile:
        """Cria ou atualiza o perfil (existe no máximo um perfil por base de dados; cada conta tem as suas)."""
        try:
            validated = CompanyProfileIn(**data)
        except ValidationError as exc:
            raise translate_validation_error(exc, profile_labels(str(data.get("profile_type", "company")))) from exc
        values = validated.model_dump(mode="json")
        with self.db.session() as s:
            profile = s.scalars(select(CompanyProfile).order_by(CompanyProfile.id).limit(1)).first()
            if profile is None:
                profile = CompanyProfile(**values)
                s.add(profile)
            else:
                for key, value in values.items():
                    setattr(profile, key, value)
            s.flush()
            return profile

    @staticmethod
    def completeness(profile: CompanyProfile | None) -> tuple[int, list[str]]:
        if profile is None:
            return 0, [PROFILE_LABELS[f] for f in COMPANY_COMPLETENESS_FIELDS]
        person = profile.profile_type == "person"
        fields = PERSON_COMPLETENESS_FIELDS if person else COMPANY_COMPLETENESS_FIELDS
        labels = profile_labels(profile.profile_type)
        missing = [labels[f] for f in fields if not getattr(profile, f)]
        filled = len(fields) - len(missing)
        return int(round(100 * filled / len(fields))), missing

    @staticmethod
    def icp(profile: CompanyProfile) -> ICP:
        return ICP(
            sectors=list(profile.target_sectors or []),
            sizes=list(profile.target_sizes or []),
            regions=list(profile.target_regions or []),
            roles=list(profile.target_roles or []),
            needs_reference=f"{profile.customer_pains}\n{profile.products_services}",
        )

    @staticmethod
    def as_context(profile: CompanyProfile) -> dict[str, Any]:
        """Representação do perfil usada nos prompts e nas respostas predefinidas."""
        data = {f: getattr(profile, f) for f in PROFILE_FIELDS}
        data["target_size_labels"] = [COMPANY_SIZE_LABELS.get(s, s) for s in profile.target_sizes or []]
        data["services_list"] = split_list(profile.products_services)
        data["pains_list"] = split_list(profile.customer_pains)
        data["is_person"] = profile.profile_type == "person"
        return data
