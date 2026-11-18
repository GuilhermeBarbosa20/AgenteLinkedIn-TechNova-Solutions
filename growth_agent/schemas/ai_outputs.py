"""Esquemas das respostas estruturadas da IA.

São tolerantes a pequenas variações comuns em modelos locais (listas maiores do que o
pedido, variações na origem), mas rejeitam respostas sem os campos essenciais.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from growth_agent.utils.text import normalize

_GENERIC_TITLE = re.compile(
    r"^(pilar( editorial)?|tema( de conteudo)?|objetivo( de comunicacao)?|campanha|ideia( de campanha)?|"
    r"chamada para acao|cta|kpi|indicador( de desempenho)?|recomendacao|item)( \d+)?$"
)


def _title_from(description: str, limit: int = 70) -> str:
    """Título curto derivado da própria descrição (primeira frase, sem cortar palavras)."""
    first = re.split(r"[.;:]\s", description.strip(), maxsplit=1)[0].rstrip(".")
    if len(first) <= limit:
        return first
    return first[:limit].rsplit(" ", 1)[0] + "…"


def _cap_list(max_items: int):
    def validator(cls, value: object) -> object:  # noqa: ANN001
        if isinstance(value, list):
            return value[:max_items]
        return value

    return validator


class StrategyItem(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=2, max_length=1500)
    objective: str = Field(min_length=2, max_length=500)
    origin: Literal["perfil", "ia"] = "ia"

    @model_validator(mode="after")
    def _specific_title(self) -> StrategyItem:
        """Modelos pequenos às vezes devolvem títulos como «Pilar editorial 1»: usa-se a descrição."""
        if _GENERIC_TITLE.match(normalize(self.title)) and len(self.description) >= 2:
            self.title = _title_from(self.description)
        return self

    @field_validator("origin", mode="before")
    @classmethod
    def _origin(cls, value: object) -> str:
        text = normalize(str(value or ""))
        if any(word in text for word in ("perfil", "profile", "facto", "fact", "utilizador", "user")):
            return "perfil"
        return "ia"


class MarketingStrategyOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    positioning: StrategyItem
    priority_audience: StrategyItem
    linkedin_value_proposition: StrategyItem
    posting_frequency: StrategyItem
    communication_objectives: list[StrategyItem] = Field(min_length=1, max_length=5)
    content_themes: list[StrategyItem] = Field(min_length=2, max_length=8)
    editorial_pillars: list[StrategyItem] = Field(min_length=2, max_length=5)
    campaign_ideas: list[StrategyItem] = Field(min_length=1, max_length=5)
    calls_to_action: list[StrategyItem] = Field(min_length=1, max_length=6)
    kpis: list[StrategyItem] = Field(min_length=2, max_length=8)
    limitations: list[str] = Field(default_factory=list, max_length=6)

    _cap_objectives = field_validator("communication_objectives", mode="before")(_cap_list(5))
    _cap_themes = field_validator("content_themes", mode="before")(_cap_list(8))
    _cap_pillars = field_validator("editorial_pillars", mode="before")(_cap_list(5))
    _cap_campaigns = field_validator("campaign_ideas", mode="before")(_cap_list(5))
    _cap_ctas = field_validator("calls_to_action", mode="before")(_cap_list(6))
    _cap_kpis = field_validator("kpis", mode="before")(_cap_list(8))
    _cap_limits = field_validator("limitations", mode="before")(_cap_list(6))


STRATEGY_SECTIONS: list[tuple[str, str, bool]] = [
    # (campo, título apresentado, é lista)
    ("positioning", "Posicionamento da marca", False),
    ("priority_audience", "Público-alvo prioritário", False),
    ("linkedin_value_proposition", "Proposta de valor para o LinkedIn", False),
    ("communication_objectives", "Objetivos de comunicação", True),
    ("editorial_pillars", "Pilares editoriais", True),
    ("content_themes", "Temas de conteúdo", True),
    ("campaign_ideas", "Ideias de campanhas", True),
    ("posting_frequency", "Frequência de publicação", False),
    ("calls_to_action", "Chamadas para ação", True),
    ("kpis", "Indicadores de desempenho", True),
]


class TextAlternatives(BaseModel):
    model_config = ConfigDict(extra="ignore")

    alternatives: list[str] = Field(min_length=2, max_length=3)

    @field_validator("alternatives", mode="before")
    @classmethod
    def _clean(cls, value: object) -> object:
        if isinstance(value, list):
            items = [str(v).strip() for v in value if str(v).strip()]
            return items[:3]
        return value


class HashtagSuggestions(BaseModel):
    model_config = ConfigDict(extra="ignore")

    hashtags: list[str] = Field(min_length=1, max_length=10)

    @field_validator("hashtags", mode="before")
    @classmethod
    def _normalize(cls, value: object) -> object:
        if not isinstance(value, list):
            return value
        tags: list[str] = []
        seen: set[str] = set()
        for raw in value:
            tag = "".join(str(raw).split()).lstrip("#")
            tag = "".join(ch for ch in tag if ch.isalnum() or ch == "_")
            if not tag:
                continue
            key = tag.lower()
            if key in seen:
                continue
            seen.add(key)
            tags.append(f"#{tag}")
        return tags[:10]


_POST_TYPE_ALIASES = {
    "educativa": "educational", "educativo": "educational", "comercial": "commercial", "storytelling": "storytelling",
    "caso de estudo": "case_study", "dica": "tip", "dica profissional": "tip", "lideranca de opiniao":
    "thought_leadership", "opiniao": "thought_leadership", "servico": "service", "apresentacao de servico": "service",
    "novidade": "news", "divulgacao de novidade": "news", "autoridade": "authority", "carrossel": "carousel",
}
_POST_TYPES = {"educational", "commercial", "storytelling", "case_study", "tip", "thought_leadership", "service",
               "news", "authority", "carousel"}


class PlanItem(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    theme: str = Field(min_length=3, max_length=200)
    post_type: str = "educational"
    objective: str = Field(default="", max_length=200)
    hook: str = Field(default="", max_length=300)
    reason: str = Field(default="", max_length=500)
    origin: Literal["dados", "perfil", "ia"] = "ia"

    @field_validator("post_type", mode="before")
    @classmethod
    def _post_type(cls, value: object) -> str:
        text = normalize(str(value or "")).replace(" ", "_")
        if text in _POST_TYPES:
            return text
        alias = _POST_TYPE_ALIASES.get(normalize(str(value or "")))
        return alias or "educational"

    @field_validator("origin", mode="before")
    @classmethod
    def _origin(cls, value: object) -> str:
        text = normalize(str(value or ""))
        if "dado" in text or "data" in text or "estatist" in text:
            return "dados"
        if "perfil" in text or "profile" in text:
            return "perfil"
        return "ia"


class ContentPlanOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    items: list[PlanItem] = Field(min_length=1, max_length=30)
    notes: list[str] = Field(default_factory=list, max_length=5)

    _cap_items = field_validator("items", mode="before")(_cap_list(30))
    _cap_notes = field_validator("notes", mode="before")(_cap_list(5))
