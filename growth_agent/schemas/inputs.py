"""Validação das entradas do utilizador (formulários e ficheiros importados)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from growth_agent.constants import (
    CompanySize,
    MessageType,
    PostLength,
    PostType,
)
from growth_agent.utils.text import extract_domain, normalize, remove_control_chars


def _clean_list(values: list[str], item_max: int = 80) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in values:
        item = remove_control_chars(str(raw)).strip()
        if not item:
            continue
        if len(item) > item_max:
            raise ValueError(f"cada valor deve ter no máximo {item_max} caracteres")
        key = normalize(item)
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(item)
    return cleaned


class _Clean(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    @field_validator("*", mode="before")
    @classmethod
    def _strip_control(cls, value: object) -> object:
        if isinstance(value, str):
            return remove_control_chars(value)
        return value


PROFILE_LABELS: dict[str, str] = {
    "profile_type": "Tipo de perfil",
    "headline": "Título profissional",
    "skills": "Competências",
    "name": "Nome da empresa",
    "sector": "Setor de atividade",
    "description": "Descrição do negócio",
    "products_services": "Produtos e serviços",
    "value_proposition": "Proposta de valor",
    "competitive_advantages": "Vantagens competitivas",
    "geographic_market": "Mercado geográfico",
    "target_audience": "Público-alvo",
    "target_sectors": "Setores-alvo",
    "target_sizes": "Dimensão das empresas pretendidas",
    "target_regions": "Regiões-alvo",
    "target_roles": "Cargos dos decisores",
    "commercial_goals": "Objetivos comerciais",
    "tone": "Tom de comunicação",
    "post_language": "Idioma das publicações",
    "customer_pains": "Principais problemas dos clientes",
    "competitors": "Principais concorrentes",
}

# Etiquetas para um perfil pessoal (profissional à procura de trabalho, clientes ou rede).
PERSON_PROFILE_LABELS: dict[str, str] = {
    **PROFILE_LABELS,
    "name": "Nome",
    "sector": "Área profissional",
    "description": "Resumo profissional",
    "products_services": "Competências e serviços que ofereces",
    "value_proposition": "Proposta de valor pessoal",
    "competitive_advantages": "Experiência e diferenciais",
    "geographic_market": "Localização e mercado",
    "target_audience": "Quem queres alcançar",
    "target_sectors": "Setores de interesse",
    "target_sizes": "Dimensão das empresas de interesse",
    "target_regions": "Regiões de interesse",
    "target_roles": "Cargos que queres contactar",
    "commercial_goals": "Objetivos profissionais",
    "customer_pains": "Problemas que resolves",
    "competitors": "Referências do setor",
}


def profile_labels(profile_type: str) -> dict[str, str]:
    return PERSON_PROFILE_LABELS if profile_type == "person" else PROFILE_LABELS


class CompanyProfileIn(_Clean):
    """Perfil de empresa ou pessoal. Num perfil pessoal, a dimensão e os cargos-alvo são opcionais."""

    profile_type: Literal["company", "person"] = "company"
    headline: str = Field(default="", max_length=220)
    skills: list[str] = Field(default_factory=list, max_length=50)
    name: str = Field(min_length=2, max_length=120)
    sector: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=20, max_length=2000)
    products_services: str = Field(min_length=5, max_length=2000)
    value_proposition: str = Field(default="", max_length=1000)
    competitive_advantages: str = Field(default="", max_length=1500)
    geographic_market: str = Field(min_length=2, max_length=300)
    target_audience: str = Field(min_length=10, max_length=1000)
    target_sectors: list[str] = Field(min_length=1, max_length=20)
    target_sizes: list[CompanySize] = Field(default_factory=list, max_length=4)
    target_regions: list[str] = Field(min_length=1, max_length=20)
    target_roles: list[str] = Field(default_factory=list, max_length=20)
    commercial_goals: str = Field(default="", max_length=1000)
    tone: str = Field(default="Profissional", min_length=2, max_length=40)
    post_language: str = Field(default="Português (Portugal)", min_length=2, max_length=40)
    customer_pains: str = Field(default="", max_length=1500)
    competitors: str = Field(default="", max_length=800)

    @field_validator("target_sectors", "target_regions", "target_roles", "skills", mode="before")
    @classmethod
    def _lists(cls, value: object) -> object:
        if isinstance(value, list):
            return _clean_list([str(v) for v in value])
        return value

    @model_validator(mode="after")
    def _company_requirements(self) -> CompanyProfileIn:
        if self.profile_type == "company":
            missing = []
            if not self.target_sizes:
                missing.append("indica pelo menos uma dimensão das empresas pretendidas")
            if not self.target_roles:
                missing.append("indica pelo menos um cargo decisor")
            if missing:
                raise ValueError("Num perfil de empresa, " + " e ".join(missing) + ".")
        return self

    @field_validator("target_sizes", mode="before")
    @classmethod
    def _sizes(cls, value: object) -> object:
        if isinstance(value, list):
            return list(dict.fromkeys(str(v) for v in value))
        return value


PROSPECT_LABELS: dict[str, str] = {
    "company_name": "Nome da empresa",
    "sector": "Setor",
    "location": "Localização",
    "size_raw": "Dimensão",
    "website": "Website",
    "contact_name": "Nome do contacto",
    "contact_role": "Cargo",
    "description": "Descrição da empresa",
    "needs": "Necessidades identificadas",
    "notes": "Notas comerciais",
}


class ProspectIn(_Clean):
    company_name: str = Field(min_length=1, max_length=150)
    sector: str = Field(default="", max_length=120)
    location: str = Field(default="", max_length=120)
    size_raw: str = Field(default="", max_length=60)
    website: str = Field(default="", max_length=200)
    contact_name: str = Field(default="", max_length=120)
    contact_role: str = Field(default="", max_length=120)
    description: str = Field(default="", max_length=1500)
    needs: str = Field(default="", max_length=1500)
    notes: str = Field(default="", max_length=1500)

    @field_validator("website")
    @classmethod
    def _website(cls, value: str) -> str:
        if value:
            try:
                extract_domain(value)
            except ValueError as exc:
                raise ValueError("website inválido (exemplo válido: www.empresa.pt)") from exc
        return value


BRIEF_LABELS: dict[str, str] = {
    "topic": "Tema",
    "objective": "Objetivo",
    "audience": "Público-alvo",
    "tone": "Tom de voz",
    "length": "Comprimento",
    "post_type": "Tipo de publicação",
    "cta": "Chamada para ação",
    "keywords": "Palavras-chave",
    "extra": "Informações adicionais",
    "pillar": "Pilar editorial",
}


class ContentBrief(_Clean):
    topic: str = Field(min_length=3, max_length=200)
    objective: str = Field(min_length=2, max_length=150)
    audience: str = Field(default="", max_length=400)
    tone: str = Field(default="Profissional", max_length=40)
    length: PostLength = PostLength.MEDIUM
    post_type: PostType = PostType.EDUCATIONAL
    cta: str = Field(default="", max_length=200)
    keywords: str = Field(default="", max_length=300)
    extra: str = Field(default="", max_length=2000)
    pillar: str = Field(default="", max_length=200)


MESSAGE_BRIEF_LABELS: dict[str, str] = {
    "message_type": "Tipo de mensagem",
    "objective": "Objetivo da abordagem",
    "tone": "Tom",
    "extra_context": "Contexto adicional",
}


class MessageBrief(_Clean):
    message_type: MessageType = MessageType.INTRO
    objective: str = Field(min_length=2, max_length=200)
    tone: str = Field(default="Profissional", max_length=40)
    extra_context: str = Field(default="", max_length=1500)


POST_LABELS: dict[str, str] = {
    "title": "Título interno",
    "content": "Conteúdo",
    "post_type": "Tipo",
    "objective": "Objetivo",
    "pillar": "Pilar",
    "planned_date": "Data planeada",
}


class PostIn(_Clean):
    title: str = Field(min_length=3, max_length=150)
    content: str = Field(min_length=10, max_length=10000)
    post_type: PostType = PostType.EDUCATIONAL
    objective: str = Field(default="", max_length=150)
    pillar: str = Field(default="", max_length=200)
