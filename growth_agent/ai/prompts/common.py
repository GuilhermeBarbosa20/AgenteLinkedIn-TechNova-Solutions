"""Regras partilhadas por todos os prompts (língua, honestidade e tratamento de dados)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from growth_agent.ai.guard import DATA_RULES, data_block

PT_PT_RULES = (
    "Escreve em português de Portugal (PT-PT), com a ortografia do Acordo Ortográfico de 1990, e nunca em "
    "português do Brasil. Usa, por exemplo, «equipa», «utilizador», «contacto», «registo», «ecrã», "
    "«telemóvel», «gerir» e «facto». Usa «estar a + infinitivo» («estamos a desenvolver») e não o gerúndio. "
    "Usa o registo formal de cortesia na terceira pessoa («a sua empresa», «gostaria de lhe propor»); nunca uses "
    "«tu», «vós» nem «você». Escreve tudo em português: nunca uses frases em inglês nem anglicismos evitáveis "
    "(por exemplo, «engajamento», «cases», «expertise», «posts», «leads»)."
)

HONESTY_RULES = (
    "Regras de honestidade obrigatórias: não inventes estatísticas, percentagens, números, estudos de "
    "mercado, clientes, testemunhos, resultados, prémios, factos sobre o setor ou informação sobre "
    "concorrentes. Usa apenas factos presentes nos dados fornecidos. Se faltar informação, assume-o em vez "
    "de a inventar. Não faças promessas comerciais exageradas nem garantias de resultados. Não inventes nomes de "
    "pessoas ou de empresas (clientes, casos ou remetentes). Em textos destinados a clientes ou ao público, não "
    "ofereças nada que não conste do perfil, como diagnósticos gratuitos, descontos, prazos ou garantias. Não "
    "afirmes que consultaste o LinkedIn, a Internet "
    "ou outras fontes externas."
)

INTERNAL_RULES = (
    "Os objetivos comerciais e os concorrentes indicados no perfil são informação interna: usa-os para orientar "
    "as recomendações, mas nunca os menciones em textos destinados a clientes ou ao público."
)


def system_prompt(role: str, *, language: str = "Português (Portugal)") -> str:
    language_rule = PT_PT_RULES if language.startswith("Português") else (
        f"Escreve o texto final em {language}, mantendo um registo profissional."
    )
    return "\n\n".join([role, language_rule, HONESTY_RULES, INTERNAL_RULES, DATA_RULES])


def _join(values: Any) -> str:
    if isinstance(values, (list, tuple)):
        return ", ".join(str(v) for v in values) or "(não indicado)"
    return str(values or "(não indicado)")


PERSON_VOICE = (
    "Perfil pessoal: os textos são escritos pela própria pessoa do perfil, na primeira pessoa do singular "
    "(«eu»), e podem usar o seu nome."
)
COMPANY_VOICE = (
    "Perfil de empresa: os textos são escritos em nome da empresa, na primeira pessoa do plural («nós»)."
)


def voice_rule(profile: Mapping[str, Any]) -> str:
    return PERSON_VOICE if profile.get("profile_type") == "person" else COMPANY_VOICE


def profile_text(profile: Mapping[str, Any]) -> str:
    if profile.get("profile_type") == "person":
        return "\n".join([
            "Tipo de perfil: pessoal",
            f"Nome: {profile.get('name', '')}",
            f"Título profissional: {profile.get('headline') or '(não indicado)'}",
            f"Área profissional: {profile.get('sector', '')}",
            f"Resumo profissional: {profile.get('description', '')}",
            f"Competências: {_join(profile.get('skills'))}",
            f"Competências e serviços que oferece: {profile.get('products_services', '')}",
            f"Proposta de valor pessoal: {profile.get('value_proposition') or '(não indicada)'}",
            f"Experiência e diferenciais: {profile.get('competitive_advantages') or '(não indicados)'}",
            f"Localização e mercado: {profile.get('geographic_market', '')}",
            f"Quem quer alcançar: {profile.get('target_audience', '')}",
            f"Setores de interesse: {_join(profile.get('target_sectors'))}",
            f"Regiões de interesse: {_join(profile.get('target_regions'))}",
            f"Cargos que quer contactar: {_join(profile.get('target_roles'))}",
            f"Objetivos profissionais: {profile.get('commercial_goals') or '(não indicados)'}",
            f"Tom de comunicação: {profile.get('tone', '')}",
            f"Problemas que resolve: {profile.get('customer_pains') or '(não indicados)'}",
        ])
    return "\n".join([
        "Tipo de perfil: empresa",
        f"Empresa: {profile.get('name', '')}",
        f"Setor: {profile.get('sector', '')}",
        f"Descrição: {profile.get('description', '')}",
        f"Produtos e serviços: {profile.get('products_services', '')}",
        f"Proposta de valor: {profile.get('value_proposition') or '(não indicada)'}",
        f"Vantagens competitivas: {profile.get('competitive_advantages') or '(não indicadas)'}",
        f"Mercado geográfico: {profile.get('geographic_market', '')}",
        f"Público-alvo: {profile.get('target_audience', '')}",
        f"Setores-alvo: {_join(profile.get('target_sectors'))}",
        f"Dimensões-alvo: {_join(profile.get('target_size_labels'))}",
        f"Regiões-alvo: {_join(profile.get('target_regions'))}",
        f"Cargos dos decisores: {_join(profile.get('target_roles'))}",
        f"Objetivos comerciais: {profile.get('commercial_goals') or '(não indicados)'}",
        f"Tom de comunicação: {profile.get('tone', '')}",
        f"Principais problemas dos clientes: {profile.get('customer_pains') or '(não indicados)'}",
        f"Concorrentes conhecidos: {profile.get('competitors') or '(não indicados)'}",
    ])


def profile_block(profile: Mapping[str, Any], limit: int = 6000) -> str:
    return data_block("perfil_empresa", profile_text(profile), limit) + "\n" + voice_rule(profile)


def profile_variables(profile: Mapping[str, Any]) -> dict[str, Any]:
    """Subconjunto do perfil usado pelas respostas predefinidas do modo de demonstração."""
    return {
        "company": profile.get("name", ""),
        "sector": profile.get("sector", ""),
        "services": profile.get("services_list", []),
        "audience": profile.get("target_audience", ""),
        "pains": profile.get("pains_list", []),
        "goals": profile.get("commercial_goals", ""),
        "regions": profile.get("target_regions", []),
        "sizes": profile.get("target_size_labels", []),
        "roles": profile.get("target_roles", []),
        "target_sectors": profile.get("target_sectors", []),
        "value_proposition": profile.get("value_proposition", ""),
        "tone": profile.get("tone", "Profissional"),
        "language": profile.get("post_language", "Português (Portugal)"),
        "is_person": profile.get("profile_type") == "person",
        "headline": profile.get("headline", ""),
        "skills": profile.get("skills", []),
    }
