"""Prompt da explicação da pontuação (a IA explica; o número vem sempre do cálculo determinístico)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from growth_agent.ai.base import AIRequest
from growth_agent.ai.guard import data_block
from growth_agent.ai.prompts.common import profile_block, profile_variables, system_prompt
from growth_agent.ai.prompts.messages import prospect_text

VERSION = "score-explain-v1"

ROLE = "És um analista comercial B2B. Explicas pontuações de forma clara para uma equipa de vendas."


def build_explain(profile: Mapping[str, Any], prospect: Mapping[str, Any], total: int, completeness: int,
                  breakdown: list[Mapping[str, Any]], qualification: str, *, field_limit: int = 4000) -> AIRequest:
    calc = "\n".join(
        f"- {c['label']}: {c['points']}/{c['weight']} ({c['status_label']}) — {c['detail']}" for c in breakdown
    )
    prompt = "\n\n".join([
        profile_block(profile, field_limit * 2),
        data_block("potencial_cliente", prospect_text(prospect), field_limit),
        data_block("calculo_pontuacao", f"Pontuação: {total}/100 ({qualification})\nCompletude: {completeness}%\n{calc}",
                   field_limit),
        "Explica em 3 a 5 frases porque é que este potencial cliente tem esta pontuação, o que a limita e que "
        "informação em falta convém confirmar. Não alteres nem recalcules a pontuação e não suponhas dados "
        "que não estão indicados.",
    ])
    return AIRequest(
        task="scoring.explain",
        prompt_version=VERSION,
        system=system_prompt(ROLE),
        prompt=prompt,
        variables={**profile_variables(profile), "prospect": dict(prospect), "total": total,
                   "completeness": completeness, "breakdown": [dict(c) for c in breakdown],
                   "qualification": qualification},
        temperature=0.3,
        max_output_tokens=400,
    )
