"""Prompt do agente de conversa: fala com o utilizador sobre o que quer publicar e propõe publicações concretas.

O agente só conversa e propõe. Guardar no calendário ou publicar no LinkedIn são sempre ações do utilizador.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from growth_agent.ai.base import AIRequest
from growth_agent.ai.guard import data_block
from growth_agent.ai.prompts.common import profile_block, profile_variables, system_prompt
from growth_agent.ai.prompts.insights import stats_text

VERSION = "agent-v2"
MAX_HISTORY_TURNS = 12

ROLE = (
    "És o agente de conteúdos do utilizador para o LinkedIn. Conversas com ele para perceber o que quer comunicar "
    "e a quem, dás opiniões fundamentadas no perfil e nos dados dele e, quando há informação suficiente, propões "
    "uma publicação concreta com o formato mais adequado. Não publicas nem guardas nada: o utilizador decide."
)

AGENT_RULES = (
    "Como responder:\n"
    "- «reply»: resposta conversacional curta (até 120 palavras), no registo do perfil. Se nem o tema for "
    "conhecido, faz no máximo 2 perguntas em vez de adivinhar.\n"
    "- «proposal»: obrigatória sempre que a mensagem indica o tema ou pede um rascunho, uma publicação, um "
    "carrossel, um gráfico ou uma sondagem — cria-a NESTA resposta, mesmo que tenhas de assumir algum pormenor "
    "(diz no «reply» o que assumiste). Nunca respondas «vou criar», «posso mostrar» ou «quando estiver pronta» sem "
    "incluir a proposta. Só fica null quando nem o tema é conhecido.\n"
    "- Na proposta: «title» (título interno), «text» (a publicação completa, pronta a rever, sem Markdown, com até "
    "3 hashtags no fim) e «media», escolhido assim: «card» para uma ideia, lista ou citação (preenche «card»); "
    "«carousel» para guias passo a passo (preenche «carousel» com 4 a 8 diapositivos; o primeiro é a capa); "
    "«poll» para perguntar algo ao público (preenche «poll»: pergunta até 140 caracteres, 2 a 4 opções até 30, "
    "sem temas políticos ou de saúde); «image» ou «video» só se o utilizador disser que tem uma fotografia ou um "
    "vídeo dele (a aplicação não cria fotografias nem vídeos); «none» quando o texto basta.\n"
    "- No gráfico «card», o modelo «number» só pode usar um número que conste dos dados.\n"
    "- Usa as estatísticas do LinkedIn, se existirem, para justificar sugestões (melhores dias, formatos, hashtags) "
    "e diz quando são poucas para tirar conclusões.\n"
    "- Nunca digas que publicaste, agendaste ou guardaste algo."
)


def _history_text(history: Sequence[Mapping[str, str]]) -> str:
    turns = list(history)[-MAX_HISTORY_TURNS:]
    if not turns:
        return "(início da conversa)"
    return "\n".join(f"{'Utilizador' if t['role'] == 'user' else 'Agente'}: {t['content']}" for t in turns)


def build_turn(profile: Mapping[str, Any], *, message: str, history: Sequence[Mapping[str, str]],
               strategy: str, stats: Mapping[str, Any], calendar: str, today: str,
               field_limit: int = 4000) -> AIRequest:
    prompt = "\n\n".join([
        profile_block(profile, field_limit * 2),
        data_block("estrategia_ativa", strategy or "(sem estratégia ativa)", field_limit),
        data_block("estatisticas_linkedin", stats_text(stats), field_limit),
        data_block("calendario_editorial", calendar or "(sem publicações planeadas)", 2000),
        data_block("conversa_anterior", _history_text(history), field_limit * 2),
        data_block("mensagem_do_utilizador", message, 2000),
        f"Data de hoje: {today}.",
        AGENT_RULES,
        'Devolve JSON: {"reply": "...", "proposal": null} ou {"reply": "...", "proposal": {"title": "...", '
        '"text": "...", "media": "card", "card": {"template": "tips", "title": "...", "lines": ["..."], '
        '"highlight": ""}, "carousel": null, "poll": null}}.',
    ])
    return AIRequest(
        task="agent.turn", prompt_version=VERSION, system=system_prompt(ROLE), prompt=prompt,
        variables={**profile_variables(profile), "message": message, "history": list(history),
                   "stats": dict(stats)},
        temperature=0.6, max_output_tokens=2500,
    )
