"""Prompt do assistente central: responde apenas com base nos dados internos selecionados."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from growth_agent.ai.base import AIRequest
from growth_agent.ai.guard import data_block
from growth_agent.ai.prompts.common import profile_block, profile_variables, system_prompt

VERSION = "assistant-v3"

ROLE = (
    "És o assistente de marketing e vendas B2B desta aplicação. Respondes apenas com base nos dados internos "
    "fornecidos (perfil, estratégia, publicações, potenciais clientes, oportunidades). Não tens acesso ao "
    "LinkedIn nem à Internet. Se os dados não chegarem para responder, di-lo e indica que informação falta. "
    "Dá respostas curtas, organizadas e acionáveis."
)


def build_answer(profile: Mapping[str, Any], question: str, tools: list[Mapping[str, Any]],
                 history: list[Mapping[str, str]], *, today: str = "", field_limit: int = 4000) -> AIRequest:
    blocks = [f"Data de hoje: {today}." if today else "", profile_block(profile, field_limit * 2)]
    for tool in tools:
        blocks.append(data_block(f"dados_{tool['name']}", f"{tool['label']}\n{tool['text']}", field_limit))
    if history:
        convo = "\n".join(f"{'Utilizador' if h['role'] == 'user' else 'Assistente'}: {h['content']}" for h in history)
        blocks.append(data_block("conversa_anterior", convo, field_limit))
    blocks.append(data_block("pergunta", question, 1500))
    blocks.append(
        "Responde à pergunta usando apenas os dados acima. Copia nomes, datas e valores exatamente como aparecem "
        "nos dados, sem os trocar entre registos. Distingue o que está em atraso do que está planeado. Quando "
        "recomendares uma ação, liga-a aos dados que a justificam. Não inventes números nem factos. A aplicação "
        "mostra ao utilizador, junto da tua resposta, os dados exatos: nunca afirmes algo que os contradiga e, se "
        "houver itens EM ATRASO, começa por eles."
    )
    return AIRequest(
        task="assistant.answer",
        prompt_version=VERSION,
        system=system_prompt(ROLE),
        prompt="\n\n".join(b for b in blocks if b),
        variables={**profile_variables(profile), "question": question, "tools": [dict(t) for t in tools]},
        temperature=0.1,
        max_output_tokens=900,
    )
