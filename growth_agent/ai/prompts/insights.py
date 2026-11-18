"""Prompts das análises do LinkedIn: plano de publicações e análise de desempenho."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from growth_agent.ai.base import AIRequest
from growth_agent.ai.guard import data_block
from growth_agent.ai.prompts.common import profile_block, profile_variables, system_prompt
from growth_agent.constants import POST_TYPE_LABELS

VERSION_PLAN = "plan-v1"
VERSION_PERFORMANCE = "performance-v1"

ROLE = (
    "És um estratega de conteúdo para o LinkedIn (marca pessoal e empresas B2B). Trabalhas com dados reais "
    "fornecidos pelo utilizador e distingues sempre o que os dados mostram do que é hipótese."
)


def _stats_text(stats: Mapping[str, Any]) -> str:
    if not stats:
        return "Sem estatísticas importadas."
    lines = [f"Métrica principal: {stats['metric_label']} · publicações com dados: {stats['posts_with_metric']} · "
             f"média: {stats['average']:.0f}"]
    for title, key in (("Melhores publicações", "best"), ("Piores publicações", "worst")):
        if stats.get(key):
            lines.append(f"{title}:")
            lines += [f"- {p['date']} · {p['value']} {stats['metric_label']} · hashtags: {', '.join(p['hashtags']) or '—'}"
                      f" · texto: {p['text']}" for p in stats[key]]
    if stats.get("hashtags"):
        lines.append("Hashtags (média por publicação, diferença face à média geral):")
        lines += [f"- {h['tag']}: {h['posts']} publicações, média {h['avg']:.0f} ({h['vs']:+.0f}%)" for h in stats["hashtags"]]
    if stats.get("weekdays"):
        lines.append("Dias da semana:")
        lines += [f"- {d['day']}: {d['posts']} publicações, média {d['avg']:.0f} ({d['vs']:+.0f}%)" for d in stats["weekdays"]]
    if stats.get("lengths"):
        lines.append("Comprimento do texto:")
        lines += [f"- {x['length']}: {x['posts']} publicações, média {x['avg']:.0f} ({x['vs']:+.0f}%)" for x in stats["lengths"]]
    return "\n".join(lines)


def build_plan(profile: Mapping[str, Any], *, count: int, pillars: list[str], stats: Mapping[str, Any],
               field_limit: int = 4000) -> AIRequest:
    types = ", ".join(f"{k} ({v})" for k, v in POST_TYPE_LABELS.items())
    prompt = "\n\n".join([
        profile_block(profile, field_limit * 2),
        data_block("pilares_estrategia", "\n".join(f"- {p}" for p in pillars) or "(sem estratégia ativa)", 2000),
        data_block("estatisticas_linkedin", _stats_text(stats), field_limit),
        f"Propõe exatamente {count} publicações para os próximos tempos, variadas e alinhadas com o perfil e os "
        "pilares. Se houver estatísticas, privilegia os temas, formatos e comprimentos que tiveram melhor "
        "desempenho, mas inclui também alguma experimentação.",
        "Para cada publicação indica: «theme» (tema concreto), «post_type» (um destes identificadores: "
        f"{types}), «objective», «hook» (primeira linha sugerida), «reason» (porque faz sentido) e «origin» "
        "(«dados» se a razão vem das estatísticas, «perfil» se vem do perfil, «ia» se é uma hipótese tua). "
        "Em «notes», até 3 observações gerais. Não marques datas: a aplicação distribui as publicações pelos "
        "melhores dias da semana.",
        'Devolve JSON no formato {"items": [...], "notes": [...]}.',
    ])
    return AIRequest(
        task="insights.plan", prompt_version=VERSION_PLAN, system=system_prompt(ROLE), prompt=prompt,
        variables={**profile_variables(profile), "count": count, "pillars": pillars, "stats": dict(stats)},
        temperature=0.5, max_output_tokens=2500,
    )


def build_performance(profile: Mapping[str, Any], stats: Mapping[str, Any], *, field_limit: int = 4000) -> AIRequest:
    prompt = "\n\n".join([
        profile_block(profile, field_limit * 2),
        data_block("estatisticas_linkedin", _stats_text(stats), field_limit * 2),
        "Analisa o desempenho destas publicações. Organiza a resposta em secções curtas: «O que os dados "
        "mostram» (só factos numéricos acima), «Hipóteses» (possíveis explicações, assinaladas como hipóteses), "
        "«Hashtags a manter, testar ou abandonar» (com base na tabela de hashtags e no perfil) e «Próximas 3 "
        "experiências». Com poucas publicações, diz que as conclusões são frágeis. Não inventes números.",
    ])
    return AIRequest(
        task="insights.performance", prompt_version=VERSION_PERFORMANCE, system=system_prompt(ROLE), prompt=prompt,
        variables={**profile_variables(profile), "stats": dict(stats)}, temperature=0.3, max_output_tokens=1200,
    )
