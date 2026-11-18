"""Prompt da estratégia de marketing."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from growth_agent.ai.base import AIRequest
from growth_agent.ai.prompts.common import profile_block, profile_variables, system_prompt

TASK = "strategy.generate"
VERSION = "strategy-v4"

ROLE = (
    "És um estratega sénior de marketing B2B e de marca pessoal no LinkedIn. Crias estratégias de conteúdo "
    "realistas, coerentes com o perfil (empresa ou pessoa) e executáveis com recursos limitados."
)

INSTRUCTIONS = """Com base exclusivamente no perfil, propõe uma estratégia de presença no LinkedIn (marketing da
empresa ou marca pessoal, conforme o tipo de perfil).

Para cada recomendação indica:
- "title": título curto, descritivo e específico (por exemplo, «Automatização na prática»), nunca genérico
  como «Pilar editorial 1» ou «KPI 2»;
- "description": explicação concreta;
- "objective": para que serve a recomendação;
- "origin": "perfil" se a informação vier diretamente do perfil fornecido, ou "ia" se for uma recomendação ou hipótese tua.

Inclui:
- positioning: posicionamento da marca;
- priority_audience: público-alvo prioritário;
- linkedin_value_proposition: proposta de valor adaptada ao LinkedIn;
- posting_frequency: frequência de publicação recomendada (realista para uma PME);
- communication_objectives: 2 a 4 objetivos de comunicação;
- editorial_pillars: 3 a 4 pilares editoriais;
- content_themes: 4 a 6 temas de conteúdo;
- campaign_ideas: 2 a 3 ideias de campanhas;
- calls_to_action: 2 a 4 chamadas para ação;
- kpis: 3 a 5 indicadores que a empresa consiga medir com dados próprios (sem valores de referência inventados);
- limitations: o que não consegues avaliar com os dados disponíveis (por exemplo, concorrência ou dados de mercado).

Não incluas estatísticas, estudos ou valores de referência do setor.
Escreve todos os campos em português de Portugal (nunca em inglês)."""


def build(profile: Mapping[str, Any], *, field_limit: int = 4000) -> AIRequest:
    prompt = f"{profile_block(profile, field_limit * 2)}\n\n{INSTRUCTIONS}"
    return AIRequest(
        task=TASK,
        prompt_version=VERSION,
        system=system_prompt(ROLE),
        prompt=prompt,
        variables=profile_variables(profile),
        temperature=0.4,
        max_output_tokens=3000,
    )
