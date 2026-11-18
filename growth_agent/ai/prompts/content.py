"""Prompts do criador de conteúdos LinkedIn."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from growth_agent.ai.base import AIRequest
from growth_agent.ai.guard import data_block
from growth_agent.ai.prompts.common import profile_block, profile_variables, system_prompt
from growth_agent.constants import CONTENT_TRANSFORMS, POST_LENGTH_LABELS, POST_TYPE_LABELS

VERSION_GENERATE = "content-v3"
VERSION_ALTERNATIVES = "content-alt-v3"
VERSION_TRANSFORM = "content-transform-v3"
VERSION_HASHTAGS = "hashtags-v1"

ROLE = (
    "És um copywriter B2B experiente em LinkedIn. Escreves publicações claras, naturais e úteis para "
    "decisores de empresas, sem frases feitas, sem repetições e sem exageros comerciais."
)

STYLE_RULES = (
    "Regras de estilo: começa com uma primeira linha que capte a atenção sem ser sensacionalista; usa "
    "parágrafos curtos; não uses mais de 3 emojis; não incluas hashtags (#) em nenhuma parte do texto (são "
    "sugeridas à parte) nem linhas separadoras; não uses formatação Markdown (asteriscos, cardinais, negrito), "
    "porque o LinkedIn não a interpreta; não escrevas rótulos como «Chamada para ação:»; termina com a chamada "
    "para ação pedida; não uses aspas à volta do texto; devolve apenas a publicação."
)

TYPE_GUIDANCE: dict[str, str] = {
    "educational": "Explica um conceito ou um problema e dá orientações práticas.",
    "commercial": "Apresenta a oferta de forma clara, ligada a um problema real do público, sem exageros.",
    "storytelling": "Conta uma situação típica de forma narrativa, sem dar nome a empresas ou pessoas e sem inventar clientes nem resultados concretos.",
    "case_study": "Estrutura como caso de estudo (contexto, desafio, abordagem, aprendizagens). Usa apenas factos fornecidos nas informações adicionais; se não houver, escreve como cenário ilustrativo e di-lo explicitamente.",
    "tip": "Partilha uma dica profissional concreta e aplicável.",
    "thought_leadership": "Defende uma opinião fundamentada sobre o tema, com argumentos e sem estatísticas inventadas.",
    "service": "Apresenta um serviço: para quem é, que problema resolve e como funciona.",
    "news": "Divulga uma novidade da empresa usando apenas os factos indicados nas informações adicionais.",
    "authority": "Demonstra conhecimento técnico com explicações rigorosas, sem números inventados.",
    "carousel": "Estrutura o texto em diapositivos numerados («Diapositivo 1:», «Diapositivo 2:», …), com um título curto e 1 a 2 frases por diapositivo, entre 6 e 8 diapositivos; a chamada para ação é o último diapositivo.",
}

LENGTH_GUIDANCE: dict[str, str] = {
    "short": "entre 400 e 700 caracteres",
    "medium": "entre 900 e 1500 caracteres",
    "long": "entre 1600 e 2500 caracteres",
}


def _brief_text(brief: Mapping[str, Any]) -> str:
    return "\n".join([
        f"Tipo de publicação: {POST_TYPE_LABELS.get(brief['post_type'], brief['post_type'])}",
        f"Tema: {brief['topic']}",
        f"Pilar editorial: {brief.get('pillar') or '(não indicado)'}",
        f"Objetivo: {brief['objective']}",
        f"Público-alvo: {brief.get('audience') or '(o do perfil)'}",
        f"Tom de voz: {brief.get('tone') or 'Profissional'}",
        f"Comprimento: {POST_LENGTH_LABELS.get(brief['length'], brief['length'])}",
        f"Chamada para ação: {brief.get('cta') or '(sugere uma adequada ao objetivo)'}",
        f"Palavras-chave: {brief.get('keywords') or '(nenhuma)'}",
        f"Informações adicionais: {brief.get('extra') or '(nenhuma)'}",
    ])


def _variables(profile: Mapping[str, Any], brief: Mapping[str, Any]) -> dict[str, Any]:
    return {**profile_variables(profile), **{k: brief.get(k, "") for k in (
        "topic", "objective", "audience", "tone", "length", "post_type", "cta", "keywords", "extra", "pillar")}}


def build_generate(profile: Mapping[str, Any], brief: Mapping[str, Any], *, field_limit: int = 4000) -> AIRequest:
    prompt = "\n\n".join([
        profile_block(profile, field_limit * 2),
        data_block("pedido_publicacao", _brief_text(brief), field_limit),
        f"Escreve uma publicação para o LinkedIn com {LENGTH_GUIDANCE[brief['length']]}.",
        TYPE_GUIDANCE.get(brief["post_type"], ""),
        STYLE_RULES,
    ])
    return AIRequest(
        task="content.generate",
        prompt_version=VERSION_GENERATE,
        system=system_prompt(ROLE, language=profile.get("post_language", "Português (Portugal)")),
        prompt=prompt,
        variables=_variables(profile, brief),
        temperature=0.7,
        max_output_tokens=1400,
    )


def build_alternatives(profile: Mapping[str, Any], brief: Mapping[str, Any], *, field_limit: int = 4000) -> AIRequest:
    prompt = "\n\n".join([
        profile_block(profile, field_limit * 2),
        data_block("pedido_publicacao", _brief_text(brief), field_limit),
        f"Escreve três versões alternativas da publicação, cada uma com {LENGTH_GUIDANCE[brief['length']]}, "
        "com abordagens diferentes: 1) começa com uma pergunta; 2) começa com uma afirmação clara; "
        "3) começa com uma situação típica do dia a dia do público.",
        TYPE_GUIDANCE.get(brief["post_type"], ""),
        STYLE_RULES,
        'Devolve JSON no formato {"alternatives": ["versão 1", "versão 2", "versão 3"]}.',
    ])
    return AIRequest(
        task="content.alternatives",
        prompt_version=VERSION_ALTERNATIVES,
        system=system_prompt(ROLE, language=profile.get("post_language", "Português (Portugal)")),
        prompt=prompt,
        variables=_variables(profile, brief),
        temperature=0.8,
        max_output_tokens=3500,
    )


TRANSFORM_INSTRUCTIONS: dict[str, str] = {
    "rewrite": "Reescreve a publicação com outras palavras, mantendo a mensagem, os factos e a chamada para ação.",
    "tone": "Reescreve a publicação com o tom «{tone}», mantendo a mensagem e os factos.",
    "shorten": "Encurta a publicação para cerca de metade, mantendo a ideia principal e a chamada para ação.",
    "expand": "Desenvolve a publicação com mais explicação e um exemplo prático, sem acrescentar factos ou números novos.",
    "improve_cta": "Mantém o texto e reescreve apenas a chamada para ação final, tornando-a mais clara e específica, sem pressão excessiva.",
}


def build_transform(profile: Mapping[str, Any], text: str, operation: str, *, tone: str = "",
                    field_limit: int = 4000) -> AIRequest:
    if operation not in TRANSFORM_INSTRUCTIONS:
        raise ValueError(f"Operação desconhecida: {operation}")
    instruction = TRANSFORM_INSTRUCTIONS[operation].format(tone=tone or "Profissional")
    prompt = "\n\n".join([
        profile_block(profile, field_limit * 2),
        data_block("publicacao_atual", text, field_limit),
        instruction,
        STYLE_RULES,
    ])
    return AIRequest(
        task="content.transform",
        prompt_version=VERSION_TRANSFORM,
        system=system_prompt(ROLE, language=profile.get("post_language", "Português (Portugal)")),
        prompt=prompt,
        variables={**profile_variables(profile), "text": text, "operation": operation,
                   "operation_label": CONTENT_TRANSFORMS[operation], "tone": tone},
        temperature=0.6,
        max_output_tokens=1600,
    )


def build_hashtags(profile: Mapping[str, Any], text: str, keywords: str, max_hashtags: int,
                   *, field_limit: int = 4000) -> AIRequest:
    count = max(1, max_hashtags)
    prompt = "\n\n".join([
        profile_block(profile, field_limit * 2),
        data_block("publicacao", text, field_limit),
        data_block("palavras_chave", keywords, 300),
        f"Sugere {count} hashtags relevantes e específicas para esta publicação, em português, sem espaços. "
        'Devolve JSON no formato {"hashtags": ["#Exemplo"]}.',
    ])
    return AIRequest(
        task="content.hashtags",
        prompt_version=VERSION_HASHTAGS,
        system=system_prompt("És um especialista em LinkedIn B2B."),
        prompt=prompt,
        variables={**profile_variables(profile), "text": text, "keywords": keywords, "max": count},
        temperature=0.3,
        max_output_tokens=200,
    )
