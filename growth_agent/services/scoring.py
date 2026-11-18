"""Lead Scoring determinístico (0–100).

A pontuação resulta exclusivamente de regras explícitas e documentadas. A IA pode
reformular a explicação, mas nunca calcula nem altera o número.

Critérios por defeito (pesos configuráveis, soma obrigatória de 100):
* Setor (30): o setor do potencial cliente coincide com um setor-alvo.
* Dimensão (20): o escalão coincide (100%) ou é adjacente a um escalão-alvo (50%).
* Localização (15): a localização pertence a uma região-alvo.
* Cargo (15): o cargo corresponde a um cargo decisor (100%) ou é de direção/gestão (50%).
* Necessidades (20): palavras-chave em comum com os problemas dos clientes e os serviços
  do perfil (2 ou mais = 100%, 1 = 50%).

Dados em falta valem 0 nesse critério e são assinalados como "Sem informação".
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from growth_agent.constants import (
    COMPANY_SIZE_LABELS,
    COMPANY_SIZE_ORDER,
    DEFAULT_PRIORITY_THRESHOLD,
    DEFAULT_QUALIFIED_THRESHOLD,
    DEFAULT_SCORING_WEIGHTS,
    DISTRICT_TO_REGION,
    PORTUGAL_ALL,
    SCORING_CRITERIA,
    CompanySize,
)
from growth_agent.services.errors import ValidationFailed
from growth_agent.utils.text import keyword_map, normalize, tokens_match

MATCH = "match"
PARTIAL = "partial"
NO_MATCH = "no_match"
MISSING = "missing"

STATUS_LABELS = {
    MATCH: "Compatível",
    PARTIAL: "Parcialmente compatível",
    NO_MATCH: "Incompatível",
    MISSING: "Sem informação",
}

SENIORITY_KEYWORDS = {
    "diretor", "diretora", "director", "head", "gestor", "gestora", "responsavel", "administrador",
    "administradora", "ceo", "cto", "cio", "coo", "cfo", "socio", "socia", "gerente", "presidente",
    "fundador", "fundadora", "owner", "manager", "chefe", "lider",
}

_SIZE_SYNONYMS: dict[str, CompanySize] = {
    "micro": CompanySize.MICRO,
    "microempresa": CompanySize.MICRO,
    "pequena": CompanySize.SMALL,
    "pequena empresa": CompanySize.SMALL,
    "small": CompanySize.SMALL,
    "media": CompanySize.MEDIUM,
    "media empresa": CompanySize.MEDIUM,
    "medium": CompanySize.MEDIUM,
    "grande": CompanySize.LARGE,
    "grande empresa": CompanySize.LARGE,
    "large": CompanySize.LARGE,
}


@dataclass(frozen=True)
class ICP:
    """Perfil de cliente ideal extraído do perfil empresarial."""

    sectors: list[str]
    sizes: list[str]
    regions: list[str]
    roles: list[str]
    needs_reference: str  # problemas dos clientes + produtos/serviços


@dataclass(frozen=True)
class ProspectFacts:
    sector: str = ""
    size_category: str | None = None
    location: str = ""
    contact_role: str = ""
    needs: str = ""


@dataclass
class CriterionResult:
    key: str
    label: str
    weight: int
    points: float
    status: str
    detail: str

    @property
    def status_label(self) -> str:
        return STATUS_LABELS[self.status]


@dataclass
class ScoreResult:
    total: int
    completeness: int
    criteria: list[CriterionResult] = field(default_factory=list)

    def breakdown(self) -> list[dict]:
        return [asdict(c) for c in self.criteria]


def parse_company_size(raw: str | None) -> CompanySize | None:
    """Converte "45", "50-249", "Pequena" ou "medium" num escalão europeu de PME."""
    if not raw:
        return None
    text = normalize(raw)
    if not text:
        return None
    if text in _SIZE_SYNONYMS:
        return _SIZE_SYNONYMS[text]
    for key, size in _SIZE_SYNONYMS.items():
        if text.startswith(key + " "):
            return size
    numbers = re.findall(r"\d+", raw.replace(".", "").replace(" ", ""))
    if numbers:
        employees = int(numbers[0])
        if employees < 10:
            return CompanySize.MICRO
        if employees < 50:
            return CompanySize.SMALL
        if employees < 250:
            return CompanySize.MEDIUM
        return CompanySize.LARGE
    return None


def validate_weights(weights: dict[str, int]) -> dict[str, int]:
    missing = [k for k in SCORING_CRITERIA if k not in weights]
    if missing:
        raise ValidationFailed("Faltam pesos para alguns critérios do Lead Scoring.")
    clean: dict[str, int] = {}
    for key in SCORING_CRITERIA:
        try:
            value = int(weights[key])
        except (TypeError, ValueError) as exc:
            raise ValidationFailed(f"O peso de «{SCORING_CRITERIA[key]}» tem de ser um número inteiro.") from exc
        if not 0 <= value <= 100:
            raise ValidationFailed(f"O peso de «{SCORING_CRITERIA[key]}» tem de estar entre 0 e 100.")
        clean[key] = value
    total = sum(clean.values())
    if total != 100:
        raise ValidationFailed(f"Os pesos têm de somar 100 (soma atual: {total}).")
    return clean


def validate_thresholds(qualified: int, priority: int) -> tuple[int, int]:
    if not (0 <= qualified <= 100 and 0 <= priority <= 100):
        raise ValidationFailed("Os limiares têm de estar entre 0 e 100.")
    if priority < qualified:
        raise ValidationFailed("O limiar «Prioritário» não pode ser inferior ao limiar «Qualificado».")
    return int(qualified), int(priority)


def qualification_label(
    total: int,
    qualified: int = DEFAULT_QUALIFIED_THRESHOLD,
    priority: int = DEFAULT_PRIORITY_THRESHOLD,
) -> str:
    if total >= priority:
        return "Prioritário"
    if total >= qualified:
        return "Qualificado"
    return "Não qualificado"


def _score_sector(facts: ProspectFacts, icp: ICP) -> tuple[float, str, str]:
    if not facts.sector.strip():
        return 0.0, MISSING, "O setor do potencial cliente não está indicado."
    sector = normalize(facts.sector)
    for target in icp.sectors:
        norm_target = normalize(target)
        if norm_target and (sector == norm_target or norm_target in sector or sector in norm_target):
            return 1.0, MATCH, f"«{facts.sector}» corresponde ao setor-alvo «{target}»."
    return 0.0, NO_MATCH, f"«{facts.sector}» não está entre os setores-alvo."


def _score_size(facts: ProspectFacts, icp: ICP) -> tuple[float, str, str]:
    if not facts.size_category:
        return 0.0, MISSING, "A dimensão da empresa não está indicada ou não foi reconhecida."
    label = COMPANY_SIZE_LABELS.get(facts.size_category, facts.size_category)
    if facts.size_category in icp.sizes:
        return 1.0, MATCH, f"A dimensão {label} é um escalão-alvo."
    idx = COMPANY_SIZE_ORDER.index(CompanySize(facts.size_category))
    for target in icp.sizes:
        if target in COMPANY_SIZE_ORDER and abs(COMPANY_SIZE_ORDER.index(CompanySize(target)) - idx) == 1:
            return 0.5, PARTIAL, f"A dimensão {label} é adjacente a um escalão-alvo."
    return 0.0, NO_MATCH, f"A dimensão {label} não corresponde aos escalões-alvo."


def location_regions(location: str) -> set[str]:
    """Regiões portuguesas (simplificadas) reconhecidas num texto de localização."""
    text = normalize(location)
    found: set[str] = set()
    for district, region in DISTRICT_TO_REGION.items():
        if re.search(rf"\b{re.escape(district)}\b", text):
            found.add(region)
    return found


def _score_location(facts: ProspectFacts, icp: ICP) -> tuple[float, str, str]:
    if not facts.location.strip():
        return 0.0, MISSING, "A localização não está indicada."
    text = normalize(facts.location)
    regions = location_regions(facts.location)
    is_portugal = bool(regions) or re.search(r"\bportugal\b", text) is not None
    for target in icp.regions:
        if target == PORTUGAL_ALL and is_portugal:
            return 1.0, MATCH, f"«{facts.location}» fica em Portugal, que é mercado-alvo."
        if target in regions:
            return 1.0, MATCH, f"«{facts.location}» pertence à região-alvo «{target}»."
        norm_target = normalize(target)
        if norm_target and re.search(rf"\b{re.escape(norm_target)}\b", text):
            return 1.0, MATCH, f"«{facts.location}» corresponde à região-alvo «{target}»."
    if regions:
        return 0.0, NO_MATCH, f"«{facts.location}» pertence a {', '.join(sorted(regions))}, fora das regiões-alvo."
    return 0.0, NO_MATCH, f"«{facts.location}» não corresponde a nenhuma região-alvo."


def _significant_tokens(text: str) -> list[str]:
    return [t for t in normalize(text).split() if len(t) >= 2 and t not in {"de", "da", "do", "e", "of", "and"}]


def _score_role(facts: ProspectFacts, icp: ICP) -> tuple[float, str, str]:
    if not facts.contact_role.strip():
        return 0.0, MISSING, "O cargo do contacto não está indicado."
    role_tokens = _significant_tokens(facts.contact_role)
    for target in icp.roles:
        target_tokens = _significant_tokens(target)
        if target_tokens and all(any(tokens_match(t, r) for r in role_tokens) for t in target_tokens):
            return 1.0, MATCH, f"«{facts.contact_role}» corresponde ao cargo decisor «{target}»."
    if any(token in SENIORITY_KEYWORDS for token in role_tokens):
        return 0.5, PARTIAL, f"«{facts.contact_role}» é um cargo de direção, mas não um dos cargos-alvo."
    return 0.0, NO_MATCH, f"«{facts.contact_role}» não corresponde aos cargos decisores definidos."


def role_match(role: str, target_roles: list[str]) -> tuple[float, str]:
    """Correspondência pública de cargos (1 = cargo-alvo, 0,5 = cargo de direção, 0 = nenhuma)."""
    icp = ICP(sectors=[], sizes=[], regions=[], roles=target_roles, needs_reference="")
    factor, _status, detail = _score_role(ProspectFacts(contact_role=role), icp)
    return factor, detail


def _score_needs(facts: ProspectFacts, icp: ICP) -> tuple[float, str, str]:
    if not facts.needs.strip():
        return 0.0, MISSING, "Não há necessidades identificadas para este potencial cliente."
    needs = keyword_map(facts.needs)
    reference = keyword_map(icp.needs_reference)
    shared = [needs[stem] for stem in needs if stem in reference]
    if len(shared) >= 2:
        return 1.0, MATCH, f"Necessidades alinhadas com a oferta (termos em comum: {', '.join(shared[:5])})."
    if len(shared) == 1:
        return 0.5, PARTIAL, f"Alinhamento parcial com a oferta (termo em comum: {shared[0]})."
    return 0.0, NO_MATCH, "As necessidades indicadas não têm termos em comum com a oferta ou os problemas dos clientes."


_SCORERS = {
    "sector": _score_sector,
    "size": _score_size,
    "location": _score_location,
    "role": _score_role,
    "needs": _score_needs,
}


def score_prospect(facts: ProspectFacts, icp: ICP, weights: dict[str, int] | None = None) -> ScoreResult:
    weights = validate_weights(weights or DEFAULT_SCORING_WEIGHTS)
    criteria: list[CriterionResult] = []
    for key, label in SCORING_CRITERIA.items():
        factor, status, detail = _SCORERS[key](facts, icp)
        criteria.append(
            CriterionResult(
                key=key,
                label=label,
                weight=weights[key],
                points=round(weights[key] * factor, 1),
                status=status,
                detail=detail,
            )
        )
    total = int(round(sum(c.points for c in criteria)))
    known = sum(1 for c in criteria if c.status != MISSING)
    completeness = int(round(100 * known / len(criteria)))
    return ScoreResult(total=max(0, min(100, total)), completeness=completeness, criteria=criteria)


def explain(result: ScoreResult, qualified: int = DEFAULT_QUALIFIED_THRESHOLD,
            priority: int = DEFAULT_PRIORITY_THRESHOLD) -> str:
    """Explicação determinística, sem IA."""
    lines = [
        f"Pontuação {result.total}/100 — {qualification_label(result.total, qualified, priority)}.",
        f"Completude dos dados: {result.completeness}%.",
    ]
    for c in result.criteria:
        points = int(c.points) if float(c.points).is_integer() else c.points
        lines.append(f"• {c.label} ({points}/{c.weight}): {c.detail}")
    missing = [c.label.lower() for c in result.criteria if c.status == MISSING]
    if missing:
        lines.append(
            "Limitação: faltam dados sobre " + ", ".join(missing)
            + ". A pontuação pode subir quando essa informação for confirmada — não é estimada."
        )
    return "\n".join(lines)
