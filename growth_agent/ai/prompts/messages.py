"""Prompts das mensagens comerciais."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from growth_agent.ai.base import AIRequest
from growth_agent.ai.guard import data_block
from growth_agent.ai.prompts.common import profile_block, profile_variables, system_prompt
from growth_agent.constants import MESSAGE_TRANSFORMS, MESSAGE_TYPE_LABELS

VERSION_GENERATE = "message-v6"
VERSION_ALTERNATIVES = "message-alt-v6"
VERSION_TRANSFORM = "message-transform-v6"

ROLE = (
    "És um profissional de vendas B2B consultivas. Escreves mensagens curtas, respeitosas e personalizadas, "
    "centradas no potencial cliente e nunca agressivas."
)

MESSAGE_RULES = (
    "Regras obrigatórias para mensagens comerciais:\n"
    "- Escreves em nome do perfil (a empresa vendedora ou a própria pessoa, num perfil pessoal). A descrição e as "
    "necessidades do destinatário dizem-lhe respeito a ele, nunca a quem escreve.\n"
    "- Começa com «Olá, <primeiro nome do contacto>.» quando o nome é conhecido (ou «Olá.» se não for) e termina "
    "com uma despedida curta seguida do nome do perfil.\n"
    "- Usa apenas a informação disponível sobre o potencial cliente; não inventes acontecimentos, notícias, "
    "publicações, conquistas ou detalhes pessoais.\n"
    "- Não sugiras familiaridade, relação prévia ou conversas anteriores, a não ser que constem do histórico "
    "de interações fornecido.\n"
    "- As necessidades identificadas são notas internas da equipa comercial: apresenta-as como hipóteses ou "
    "desafios comuns no setor (por exemplo, «Muitas empresas de logística enfrentam…»), nunca como algo que o "
    "cliente disse, mencionou ou que foi observado.\n"
    "{identity_rule}\n"
    "- Não prometas resultados nem uses números que não estejam nos dados.\n"
    "- Nunca deixes marcadores por preencher (como «XYZ», «[Nome]» ou «<empresa>»).\n"
    "- Máximo de 900 caracteres, um único pedido claro e uma despedida simples.\n"
    "- Assina apenas com o nome do perfil.\n"
    "- Devolve apenas o texto da mensagem."
)

COMPANY_IDENTITY_RULE = (
    "- Perfil de empresa: não te apresentes com um nome próprio, porque não sabes quem vai enviar a mensagem; "
    "apresenta a empresa pelo nome que consta do perfil."
)
PERSON_IDENTITY_RULE = (
    "- Perfil pessoal: escreves em nome próprio. Apresenta-te com o nome e o título profissional do perfil. Não "
    "escrevas em nome de uma empresa, marca ou «solução» e não inventes nomes de empresas; fala da tua experiência "
    "e competências."
)


def message_rules(profile_type: str) -> str:
    return MESSAGE_RULES.format(identity_rule=PERSON_IDENTITY_RULE if profile_type == "person"
                                else COMPANY_IDENTITY_RULE)


TYPE_GUIDANCE: dict[str, str] = {
    "intro": "Primeira abordagem: apresenta brevemente a empresa vendedora, liga a oferta a uma necessidade identificada e propõe uma conversa curta.",
    "after_interaction": "Mensagem na sequência da última interação registada: refere-a de forma factual e propõe o passo seguinte.",
    "follow_up": "Seguimento de um contacto anterior registado: retoma o assunto sem pressão e acrescenta valor.",
    "interest_reply": "Resposta a interesse demonstrado (registado no histórico): agradece, responde e propõe o passo seguinte.",
    "meeting_proposal": "Proposta de reunião concreta: objetivo da reunião, duração curta e duas opções de agenda genéricas (sem datas inventadas).",
    "objection_reply": "Resposta a uma objeção indicada no contexto adicional: reconhece-a, responde com argumentos honestos e propõe um passo pequeno.",
    "reactivation": "Reativação de uma oportunidade parada: retoma o contacto com base no histórico registado, sem culpabilizar.",
}


def prospect_text(prospect: Mapping[str, Any]) -> str:
    return "\n".join([
        f"Empresa: {prospect.get('company_name', '')}",
        f"Setor: {prospect.get('sector') or '(não indicado)'}",
        f"Localização: {prospect.get('location') or '(não indicada)'}",
        f"Dimensão: {prospect.get('size_label') or '(não indicada)'}",
        f"Contacto: {prospect.get('contact_name') or '(não indicado)'}",
        f"Cargo: {prospect.get('contact_role') or '(não indicado)'}",
        f"Descrição: {prospect.get('description') or '(não indicada)'}",
        f"Necessidades identificadas: {prospect.get('needs') or '(não indicadas)'}",
        f"Notas comerciais: {prospect.get('notes') or '(sem notas)'}",
    ])


def history_text(interactions: list[Mapping[str, Any]]) -> str:
    if not interactions:
        return "Não existem interações registadas com esta empresa."
    return "\n".join(f"- {i['date']} · {i['kind']}: {i['summary']}" for i in interactions)


def _variables(profile: Mapping[str, Any], prospect: Mapping[str, Any], brief: Mapping[str, Any],
               interactions: list[Mapping[str, Any]]) -> dict[str, Any]:
    return {
        **profile_variables(profile),
        "prospect": dict(prospect),
        "message_type": brief["message_type"],
        "objective": brief.get("objective", ""),
        "tone": brief.get("tone", ""),
        "extra_context": brief.get("extra_context", ""),
        "interactions": [dict(i) for i in interactions],
    }


# Perfil pessoal: a pessoa escreve em nome próprio, de acordo com os seus objetivos profissionais
# (procurar trabalho, clientes ou alargar a rede), e não em nome de uma empresa.
PERSON_TYPE_GUIDANCE: dict[str, str] = {
    **TYPE_GUIDANCE,
    "intro": "Primeira abordagem em nome próprio: apresenta-te com o nome e o título profissional do perfil, liga a "
             "tua experiência a um interesse ou necessidade do destinatário e, conforme os objetivos profissionais, "
             "propõe uma conversa curta (por exemplo, sobre oportunidades ou colaboração).",
    "meeting_proposal": "Proposta de conversa em nome próprio: objetivo concreto ligado aos teus objetivos "
                        "profissionais, duração curta e duas opções de agenda genéricas (sem datas inventadas).",
}



def _base_prompt(profile, prospect, brief, interactions, field_limit) -> list[str]:  # noqa: ANN001
    person = profile.get("profile_type") == "person"
    guidance = (PERSON_TYPE_GUIDANCE if person else TYPE_GUIDANCE)[brief["message_type"]]
    return [
        profile_block(profile, field_limit * 2),
        data_block("potencial_cliente", prospect_text(prospect), field_limit),
        data_block("historico_interacoes", history_text(interactions), field_limit),
        data_block("contexto_adicional", brief.get("extra_context") or "(nenhum)", field_limit),
        f"Tipo de mensagem: {MESSAGE_TYPE_LABELS[brief['message_type']]}. {guidance}",
        f"Objetivo da abordagem: {brief.get('objective')}. Tom: {brief.get('tone') or 'Profissional'}.",
        message_rules(profile.get("profile_type", "company"))
        + "\n- Não uses formatação Markdown (asteriscos, negrito): o LinkedIn não a interpreta.",
    ]


def build_generate(profile, prospect, brief, interactions, *, field_limit: int = 4000) -> AIRequest:  # noqa: ANN001
    return AIRequest(
        task="message.generate",
        prompt_version=VERSION_GENERATE,
        system=system_prompt(ROLE),
        prompt="\n\n".join(_base_prompt(profile, prospect, brief, interactions, field_limit)),
        variables=_variables(profile, prospect, brief, interactions),
        temperature=0.6,
        max_output_tokens=600,
    )


def build_alternatives(profile, prospect, brief, interactions, *, field_limit: int = 4000) -> AIRequest:  # noqa: ANN001
    parts = _base_prompt(profile, prospect, brief, interactions, field_limit)
    parts.append(
        "Escreve três versões alternativas com abordagens diferentes (mais direta, mais consultiva e mais breve). "
        'Devolve JSON no formato {"alternatives": ["versão 1", "versão 2", "versão 3"]}.'
    )
    return AIRequest(
        task="message.alternatives",
        prompt_version=VERSION_ALTERNATIVES,
        system=system_prompt(ROLE),
        prompt="\n\n".join(parts),
        variables=_variables(profile, prospect, brief, interactions),
        temperature=0.8,
        max_output_tokens=1800,
    )


TRANSFORM_INSTRUCTIONS: dict[str, str] = {
    "shorten": "Encurta a mensagem para cerca de metade, mantendo o pedido principal.",
    "formal": "Reescreve a mensagem com um registo mais formal.",
    "warmer": "Reescreve a mensagem com um tom mais próximo, sem sugerir familiaridade inexistente.",
    "stronger_ask": "Reescreve o final para propor uma reunião curta de forma clara e concreta, sem pressão.",
    "custom": "Aplica a seguinte instrução do utilizador, respeitando sempre as regras obrigatórias: {instruction}",
}


def build_transform(profile, prospect, text: str, operation: str, interactions, *, instruction: str = "",  # noqa: ANN001
                    field_limit: int = 4000) -> AIRequest:
    if operation not in TRANSFORM_INSTRUCTIONS:
        raise ValueError(f"Operação desconhecida: {operation}")
    instruction_text = TRANSFORM_INSTRUCTIONS[operation].format(instruction=instruction[:500])
    prompt = "\n\n".join([
        profile_block(profile, field_limit * 2),
        data_block("potencial_cliente", prospect_text(prospect), field_limit),
        data_block("historico_interacoes", history_text(interactions), field_limit),
        data_block("mensagem_atual", text, field_limit),
        instruction_text,
        message_rules(profile.get("profile_type", "company")),
    ])
    return AIRequest(
        task="message.transform",
        prompt_version=VERSION_TRANSFORM,
        system=system_prompt(ROLE),
        prompt=prompt,
        variables={**profile_variables(profile), "prospect": dict(prospect), "text": text, "operation": operation,
                   "operation_label": MESSAGE_TRANSFORMS[operation], "instruction": instruction,
                   "interactions": [dict(i) for i in interactions]},
        temperature=0.6,
        max_output_tokens=600,
    )
