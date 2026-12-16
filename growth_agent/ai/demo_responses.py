"""Respostas predefinidas do modo de demonstração.

São modelos de texto preenchidos com dados do perfil e do pedido. Não há geração por IA:
a interface identifica sempre estas respostas como "Resposta predefinida". Seguem as
mesmas regras de honestidade dos prompts (sem números, testemunhos ou resultados inventados).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from growth_agent.utils.text import first_name

Vars = Mapping[str, Any]


def _services(v: Vars) -> list[str]:
    services = [s for s in v.get("services") or [] if s]
    return services or ["os nossos serviços"]


def _pains(v: Vars) -> list[str]:
    pains = [p for p in v.get("pains") or [] if p]
    return pains or ["processos pouco eficientes"]


def _lower_first(text: str) -> str:
    """Primeira letra em minúscula, exceto em siglas (ex.: «PME», «ERP»)."""
    if not text:
        return text
    first_word = text.split()[0]
    if len(first_word) > 1 and first_word[:2].isupper():
        return text
    return text[:1].lower() + text[1:]


def _item(title: str, description: str, objective: str, origin: str = "ia") -> dict[str, str]:
    return {"title": title, "description": description, "objective": objective, "origin": origin}


# --- Estratégia -----------------------------------------------------------------

def strategy(v: Vars) -> dict[str, Any]:
    company = v.get("company") or "A empresa"
    services = _services(v)
    pains = _pains(v)
    audience = v.get("audience") or "decisores de PME"
    roles = ", ".join(v.get("roles") or []) or "decisores"
    regions = ", ".join(v.get("regions") or []) or "o mercado definido"
    return {
        "positioning": _item(
            f"{company}: parceiro prático de digitalização",
            f"Posicionar a {company} como a empresa que ajuda {_lower_first(audience)} a resolver "
            f"{_lower_first(pains[0])}, com projetos por fases e linguagem não técnica.",
            "Diferenciar a marca pela clareza e pelo foco em problemas concretos, em vez de tecnologia genérica.",
        ),
        "priority_audience": _item(
            f"{roles} em {regions}",
            f"Público definido no perfil: {audience}. Prioridade aos cargos {roles}.",
            "Concentrar os conteúdos e a prospeção nas pessoas que decidem a compra.",
            "perfil",
        ),
        "linkedin_value_proposition": _item(
            "Menos trabalho manual, mais visibilidade sobre a operação",
            f"Mostrar como {_lower_first(services[0])} e {_lower_first(services[-1])} reduzem tarefas repetitivas "
            "e melhoram a informação disponível para decidir, sem prometer resultados quantificados.",
            "Traduzir a oferta para benefícios que um decisor reconhece no seu dia a dia.",
        ),
        "posting_frequency": _item(
            "2 publicações por semana",
            "Duas publicações semanais (por exemplo, terça e quinta), alternando pilares. "
            "É um ritmo sustentável para uma PME sem equipa de marketing dedicada.",
            "Manter presença regular sem comprometer a qualidade.",
        ),
        "communication_objectives": [
            _item("Notoriedade junto do público-alvo",
                  "Tornar a marca reconhecida pelos decisores das empresas-alvo.",
                  "Criar familiaridade antes da abordagem comercial."),
            _item("Educação sobre o problema",
                  f"Ajudar o público a reconhecer o custo de {_lower_first(pains[0])}.",
                  "Gerar procura informada pelos serviços."),
            _item("Geração de conversas comerciais",
                  "Converter interesse em pedidos de conversa através de chamadas para ação claras.",
                  "Alimentar o pipeline comercial com contactos qualificados."),
        ],
        "editorial_pillars": [
            _item("Problemas do dia a dia",
                  f"Conteúdos sobre {', '.join(_lower_first(p) for p in pains[:3])}.",
                  "Mostrar que a empresa compreende a realidade do público."),
            _item("Como fazemos",
                  f"Explicar a metodologia e os serviços: {', '.join(services[:4])}.",
                  "Dar confiança sobre a forma de trabalhar."),
            _item("Guias práticos",
                  "Dicas e listas de verificação aplicáveis sem necessidade de contratar serviços.",
                  "Gerar valor imediato e autoridade."),
            _item("Bastidores da equipa",
                  "Pessoas, valores e forma de trabalhar da empresa.",
                  "Humanizar a marca e reforçar a proximidade."),
        ],
        "content_themes": [
            _item("Sinais de que um processo deve ser automatizado",
                  "Lista prática para o leitor avaliar a própria operação.", "Educar e gerar identificação."),
            _item("Da folha de cálculo ao sistema integrado",
                  "Etapas de uma transição gradual, sem paragens na operação.", "Reduzir o receio da mudança."),
            _item("Perguntas a fazer antes de contratar software à medida",
                  "Guia para decisores avaliarem fornecedores.", "Posicionar a empresa como conselheira."),
            _item("IA aplicada a PME: onde faz sentido começar",
                  "Casos de uso realistas e limitações da IA.", "Mostrar conhecimento sem exagerar promessas."),
            _item("Erros comuns em projetos de digitalização",
                  "Aprendizagens gerais do setor, sem números inventados.", "Construir autoridade."),
        ],
        "campaign_ideas": [
            _item("Mês da automatização",
                  "Quatro semanas de conteúdos sobre processos repetitivos, a terminar com um convite para "
                  "uma conversa de diagnóstico de 30 minutos.",
                  "Gerar pedidos de conversa num período concentrado."),
            _item("Guia «Antes de digitalizar»",
                  "Série de publicações em carrossel com uma lista de verificação para decisores.",
                  "Criar um conteúdo de referência que pode ser reutilizado na prospeção."),
        ],
        "calls_to_action": [
            _item("Conversa de diagnóstico",
                  "«Quer perceber por onde começar? Envie-nos mensagem para uma conversa de 20 minutos.»",
                  "Converter interesse em contacto direto."),
            _item("Partilha de experiência",
                  "«Que processo gostaria de deixar de fazer manualmente? Partilhe nos comentários.»",
                  "Gerar interação e aprender com o público."),
        ],
        "kpis": [
            _item("Publicações feitas por semana", "Contagem a partir do calendário editorial desta aplicação.",
                  "Medir a consistência da execução."),
            _item("Conversas comerciais iniciadas", "Interações registadas no CRM com origem no LinkedIn.",
                  "Medir o impacto comercial dos conteúdos."),
            _item("Reuniões marcadas", "Oportunidades que chegam a «Reunião planeada».",
                  "Medir a conversão da prospeção."),
            _item("Interações por publicação",
                  "Reações e comentários, registados manualmente a partir do LinkedIn.",
                  "Avaliar que temas geram mais interesse."),
        ],
        "limitations": [
            "Não foram analisados dados de mercado, de concorrência ou do LinkedIn: a estratégia baseia-se apenas no perfil.",
            "A frequência recomendada é um ponto de partida a ajustar com os resultados registados.",
            "Esta é uma resposta predefinida do modo de demonstração e não uma análise feita por IA.",
        ],
    }


# --- Conteúdos -------------------------------------------------------------------

_HOOKS = {
    "question": "Quantas horas por semana a sua equipa dedica a tarefas que podiam ser automáticas?",
    "statement": "A digitalização não começa com tecnologia. Começa com um processo bem escolhido.",
    "situation": "Segunda-feira, 9h00. O relatório semanal ainda está a ser montado à mão, a partir de três folhas de cálculo.",
}

_TYPE_INTROS = {
    "educational": "Tema de hoje: «{topic}». Vale a pena perceber o que está realmente em jogo.",
    "commercial": "Sobre «{topic}»: na {company} começamos sempre pelo problema, e só depois pela ferramenta.",
    "storytelling": "Imagine uma empresa industrial típica, com uma equipa experiente e processos que cresceram ao longo dos anos.",
    "case_study": "Cenário ilustrativo (não é um cliente real): uma PME decide trabalhar o tema «{topic}».",
    "tip": "Uma dica prática sobre «{topic}»:",
    "thought_leadership": "Uma opinião sobre «{topic}»: é sobretudo uma questão de gestão, e não apenas de tecnologia.",
    "service": "Como trabalhamos «{topic}» na {company}.",
    "news": "Novidade na {company}: «{topic}».",
    "authority": "«{topic}»: o que realmente faz a diferença, do ponto de vista técnico.",
}

_BODY = [
    "Muitas empresas lidam com {pain} e acabam por compensar com mais horas de trabalho. O problema raramente é a equipa — é o processo.",
    "O primeiro passo é escolher um processo concreto, medir como funciona hoje e definir o que significa «melhor» para a sua empresa.",
    "Depois, avance por fases curtas. Cada fase deve entregar algo utilizável, para que a equipa veja valor cedo e participe nas decisões.",
    "Ferramentas como {service} só fazem sentido quando resolvem um problema identificado. A tecnologia é o meio, não o objetivo.",
    "E não subestime a formação: uma solução que a equipa não domina acaba esquecida, por melhor que seja.",
]


def _cta(v: Vars) -> str:
    return v.get("cta") or "Se este tema é relevante para a sua empresa, envie-nos mensagem — teremos todo o gosto em conversar."


def _paragraph_count(length: str) -> int:
    return {"short": 2, "medium": 3, "long": 5}.get(length, 3)


# Perfil pessoal: primeira pessoa do singular.
_PERSON_INTROS = {
    **_TYPE_INTROS,
    "commercial": "Sobre «{topic}»: no meu trabalho começo sempre pelo problema, e só depois pela ferramenta.",
    "service": "Como trabalho «{topic}».",
    "news": "Uma novidade que quero partilhar: «{topic}».",
    "thought_leadership": "A minha opinião sobre «{topic}»: é sobretudo uma questão de gestão, e não apenas de tecnologia.",
}


def _build_post(v: Vars, hook_key: str | None = None) -> str:
    topic = str(v.get("topic") or "transformação digital").strip().rstrip(".")
    company = v.get("company") or "nossa empresa"
    pains = _pains(v)
    services = _services(v)
    post_type = v.get("post_type") or "educational"
    if post_type == "carousel":
        return _build_carousel(v)
    intros = _PERSON_INTROS if v.get("is_person") else _TYPE_INTROS
    hook = _HOOKS[hook_key] if hook_key else intros.get(post_type, intros["educational"]).format(
        topic=topic, company=company)
    paragraphs = [p.format(pain=_lower_first(pains[0]), service=_lower_first(services[0]))
                  for p in _BODY[: _paragraph_count(v.get("length") or "medium")]]
    if post_type == "news" and v.get("extra"):
        paragraphs.insert(0, str(v["extra"]).strip())
    if post_type == "case_study":
        paragraphs.append("Este é um cenário ilustrativo, construído para explicar a abordagem — não descreve um projeto real.")
    lines = [hook, "", *[p for para in paragraphs for p in (para, "")], _cta(v)]
    return "\n".join(lines).strip()


def _build_carousel(v: Vars) -> str:
    topic = v.get("topic") or "a digitalização de processos"
    pains = _pains(v)
    slides = [
        f"Diapositivo 1: {topic.capitalize()} — por onde começar?",
        f"Diapositivo 2: O sinal de alerta — {_lower_first(pains[0])}.",
        "Diapositivo 3: Escolha um processo concreto e descreva-o como funciona hoje.",
        "Diapositivo 4: Defina o que significa «melhor» para a sua equipa.",
        "Diapositivo 5: Avance por fases curtas, com entregas utilizáveis.",
        "Diapositivo 6: Envolva quem usa o processo todos os dias.",
        f"Diapositivo 7: {_cta(v)}",
    ]
    return "\n\n".join(slides)


def content_generate(v: Vars) -> str:
    return _build_post(v)


def content_alternatives(v: Vars) -> dict[str, list[str]]:
    return {"alternatives": [_build_post(v, "question"), _build_post(v, "statement"), _build_post(v, "situation")]}


_TONE_OPENERS = {
    "Profissional": "",
    "Próximo": "Vamos falar com franqueza: ",
    "Inspirador": "Há mudanças que começam com uma decisão simples. ",
    "Técnico": "Do ponto de vista técnico: ",
    "Direto": "Sem rodeios: ",
    "Formal": "Gostaríamos de partilhar uma reflexão. ",
}


def content_transform(v: Vars) -> str:
    text = str(v.get("text") or "").strip()
    operation = v.get("operation")
    paragraphs = [p for p in text.split("\n\n") if p.strip()]
    if not paragraphs:
        return text
    if operation == "shorten":
        keep = max(2, (len(paragraphs) + 1) // 2)
        result = paragraphs[: keep - 1] + [paragraphs[-1]] if len(paragraphs) > keep else paragraphs
        return "\n\n".join(result)
    if operation == "expand":
        extra = ("Na prática, isto significa começar por uma conversa com quem executa o processo, "
                 "mapear os passos atuais e identificar onde se perde mais tempo — antes de escolher qualquer ferramenta.")
        return "\n\n".join(paragraphs[:-1] + [extra, paragraphs[-1]])
    if operation == "improve_cta":
        cta = ("Quer perceber se faz sentido para a sua empresa? Envie-nos mensagem e marcamos uma conversa de "
               "20 minutos, sem compromisso.")
        return "\n\n".join(paragraphs[:-1] + [cta])
    if operation == "tone":
        opener = _TONE_OPENERS.get(v.get("tone") or "Profissional", "")
        first = paragraphs[0]
        return "\n\n".join([opener + _lower_first(first) if opener else first, *paragraphs[1:]])
    if operation == "rewrite":
        return "\n\n".join([_HOOKS["statement"], *paragraphs[1:]])
    return text


def content_hashtags(v: Vars) -> dict[str, list[str]]:
    candidates: list[str] = []
    for keyword in str(v.get("keywords") or "").split(","):
        if keyword.strip():
            candidates.append("".join(w.capitalize() for w in keyword.split()))
    candidates += ["TransformaçãoDigital", "PME", "Automatização", "GestãoDeProcessos", "Inovação"]
    seen: list[str] = []
    for tag in candidates:
        if tag and tag.lower() not in {s.lower() for s in seen}:
            seen.append(tag)
    return {"hashtags": [f"#{t}" for t in seen[: max(1, int(v.get("max") or 3))]]}


# --- Mensagens ---------------------------------------------------------------------

def _greeting(prospect: Mapping[str, Any]) -> str:
    name = first_name(prospect.get("contact_name"))
    return f"Olá, {name}." if name else "Olá."


def _need_phrase(prospect: Mapping[str, Any]) -> str:
    needs = str(prospect.get("needs") or "").strip().rstrip(".")
    if needs:
        return f"Pela informação que temos, um dos temas em cima da mesa é: {_lower_first(needs)}."
    sector = prospect.get("sector")
    return f"Trabalhamos com empresas do setor {_lower_first(sector)}." if sector else ""


def _last_interaction(v: Vars) -> str:
    interactions = v.get("interactions") or []
    if not interactions:
        return ""
    last = interactions[-1]
    return f"Na sequência do contacto de {last['date']} ({_lower_first(last['kind'])}),"


def _signature(v: Vars) -> str:
    return f"Com os melhores cumprimentos,\n{v.get('company') or 'A equipa'}"


def _message(v: Vars, variant: int = 0) -> str:
    prospect = v.get("prospect") or {}
    company = v.get("company") or "a nossa empresa"
    services = _services(v)
    mtype = v.get("message_type") or "intro"
    greeting = _greeting(prospect)
    need = _need_phrase(prospect)
    target = prospect.get("company_name") or "a vossa empresa"
    if mtype == "intro":
        presentation = (
            f"Chamo-me {company}{', ' + _lower_first(v['headline']) if v.get('headline') else ''}. Trabalho em "
            f"áreas como {_lower_first(services[0])} e {_lower_first(services[-1])}."
            if v.get("is_person") else
            f"Sou da {company}. Trabalhamos com PME em áreas como {_lower_first(services[0])} e "
            f"{_lower_first(services[-1])}."
        )
        body = [
            presentation,
            need,
            f"Faria sentido uma conversa de 20 minutos para perceber se podemos ser úteis à {target}?",
        ]
    elif mtype == "meeting_proposal":
        body = [
            need,
            "Proponho uma reunião de 30 minutos, por videochamada, para conhecermos melhor a vossa realidade e "
            "partilharmos como costumamos abordar este tipo de desafio.",
            "Prefere no início ou no fim da semana? Adapto-me à sua agenda.",
        ]
    elif mtype == "objection_reply":
        objection = str(v.get("extra_context") or "").strip().rstrip(".")
        body = [
            f"Obrigado pela franqueza quanto a: {_lower_first(objection)}." if objection else "Obrigado pela franqueza.",
            "É uma preocupação legítima. Costumamos começar por uma fase curta e bem delimitada, para que a decisão "
            "de continuar seja tomada com informação concreta.",
            "Se fizer sentido, posso explicar como funcionaria essa primeira fase numa conversa breve.",
        ]
    else:  # tipos que pressupõem histórico registado
        reference = _last_interaction(v)
        follow = {
            "after_interaction": "gostaria de propor o passo seguinte: uma conversa curta para aprofundar as vossas prioridades.",
            "follow_up": "retomo o tema para saber se faz sentido avançarmos com uma conversa.",
            "interest_reply": "agradeço o interesse. Posso partilhar mais detalhes sobre a nossa abordagem numa conversa curta.",
            "reactivation": "volto a contactar para perceber se este tema voltou a ser prioritário para a "
                            f"{target}.",
        }.get(mtype, "gostaria de dar seguimento ao nosso contacto.")
        body = [f"{reference} {follow}".strip(), need]
    if variant == 1:
        body = [b for b in body if b][:2] + ["Fico a aguardar a sua resposta."]
    elif variant == 2:
        body = [b for b in body if b][-1:]
    parts = [greeting, *[b for b in body if b], _signature(v)]
    return "\n\n".join(parts)


def message_generate(v: Vars) -> str:
    return _message(v)


def message_alternatives(v: Vars) -> dict[str, list[str]]:
    return {"alternatives": [_message(v, 0), _message(v, 1), _message(v, 2)]}


def message_transform(v: Vars) -> str:
    text = str(v.get("text") or "").strip()
    operation = v.get("operation")
    paragraphs = [p for p in text.split("\n\n") if p.strip()]
    if operation == "shorten" and len(paragraphs) > 3:
        return "\n\n".join([paragraphs[0], paragraphs[-2], paragraphs[-1]])
    if operation == "formal":
        return text.replace("Olá,", "Caro(a)").replace("Olá.", "Caro(a) responsável,")
    if operation == "warmer":
        return text.replace("Com os melhores cumprimentos,", "Um abraço e bom trabalho,")
    if operation == "stronger_ask" and paragraphs:
        ask = "Tem disponibilidade para uma conversa de 20 minutos na próxima semana? Indique-me o dia que lhe for mais conveniente."
        return "\n\n".join(paragraphs[:-1] + [ask, paragraphs[-1]])
    return text


# --- Pontuação e assistente ------------------------------------------------------------

def scoring_explain(v: Vars) -> str:
    breakdown = v.get("breakdown") or []
    strong = [c["label"].lower() for c in breakdown if c.get("status") == "match"]
    weak = [c["label"].lower() for c in breakdown if c.get("status") in {"no_match", "partial"}]
    missing = [c["label"].lower() for c in breakdown if c.get("status") == "missing"]
    text = [f"A pontuação de {v.get('total')}/100 ({v.get('qualification')}) resulta das regras configuradas."]
    if strong:
        text.append(f"Os pontos fortes são: {', '.join(strong)}.")
    if weak:
        text.append(f"A compatibilidade é limitada em: {', '.join(weak)}.")
    if missing:
        text.append(f"Convém confirmar {', '.join(missing)}, porque esses critérios não puderam ser avaliados.")
    text.append("Explicação gerada por regras fixas no modo de demonstração (sem IA).")
    return " ".join(text)


def assistant_answer(v: Vars) -> str:
    tools = v.get("tools") or []
    lines = ["Com base nos dados guardados na aplicação:"]
    primary = [t for t in tools if t.get("primary", "1") == "1"]
    for tool in primary:
        lines.append(f"\n**{tool['label']}**\n{tool['text']}")
    suggestions = [t.get("suggestion") for t in primary if t.get("suggestion")]
    if suggestions:
        lines.append("\n**Sugestão**\n" + "\n".join(f"- {s}" for s in suggestions))
    lines.append(
        "\n_Modo de demonstração: o assistente organiza os dados existentes com regras fixas; "
        "não há análise por IA. Ativa a IA local para respostas elaboradas._"
    )
    return "\n".join(lines)


# --- Análises do LinkedIn --------------------------------------------------------------------------

_PLAN_TYPES = ["educational", "tip", "storytelling", "thought_leadership", "carousel", "service", "authority"]
_PLAN_ANGLES = [
    ("{t}: sinais de alerta", "Quantas destas situações reconhece na sua equipa?"),
    ("{t}: 3 erros comuns", "O erro mais caro raramente é o mais visível."),
    ("{t}: como começar sem parar a operação", "Começar pequeno também é estratégia."),
    ("{t}: uma lição aprendida", "Há uma lição que demorei a aceitar."),
    ("{t}: mitos e factos", "Nem tudo o que se diz sobre este tema é verdade."),
    ("{t}: checklist rápida", "Guarde esta lista para a próxima reunião de equipa."),
    ("{t}: perguntas antes de investir", "Antes de decidir, vale a pena perguntar."),
]


def _pct(value: float) -> str:
    return f"{value:+.0f}%"


def insights_plan(v: Vars) -> dict[str, Any]:
    count = max(1, int(v.get("count") or 3))
    pillars = [p for p in v.get("pillars") or [] if p] or _services(v)
    stats = v.get("stats") or {}
    best_tags = [h["tag"] for h in stats.get("hashtags", []) if h.get("vs", 0) > 0][:2]
    items = []
    for i in range(count):
        topic = pillars[i % len(pillars)]
        theme, hook = _PLAN_ANGLES[i % len(_PLAN_ANGLES)]
        from_data = bool(best_tags) and i % 2 == 0
        items.append({
            "theme": theme.format(t=topic),
            "post_type": _PLAN_TYPES[i % len(_PLAN_TYPES)],
            "objective": "Reforçar autoridade" if i % 3 else "Gerar conversas comerciais",
            "hook": hook,
            "reason": (f"Os teus posts com {', '.join(best_tags)} tiveram desempenho acima da média." if from_data
                       else f"Liga o pilar «{pillars[i % len(pillars)]}» a um formato diferente para variar."),
            "origin": "dados" if from_data else "perfil",
        })
    return {"items": items, "notes": [
        "Plano gerado com modelos de texto fixos (modo de demonstração, sem IA).",
        "As datas são atribuídas pela aplicação aos melhores dias da semana segundo as tuas estatísticas.",
    ]}


def insights_performance(v: Vars) -> str:
    stats = v.get("stats") or {}
    if not stats:
        return "Ainda não há estatísticas importadas para analisar."
    label = stats.get("metric_label", "impressões")
    lines = ["**O que os dados mostram**",
             f"- {stats.get('posts_with_metric')} publicações com dados; média de {stats.get('average', 0):.0f} {label}."]
    best = stats.get("best") or []
    if best:
        lines.append(f"- A melhor publicação ({best[0]['date']}) teve {best[0]['value']} {label}.")
    tags = stats.get("hashtags") or []
    up = [h for h in tags if h["vs"] > 0]
    down = [h for h in tags if h["vs"] < 0]
    days = stats.get("weekdays") or []
    if days:
        lines.append(f"- Melhor dia: {days[0]['day']} ({_pct(days[0]['vs'])} face à média; poucas publicações por dia "
                     "tornam esta conclusão frágil).")
    lines += ["", "**Hashtags a manter, testar ou abandonar**"]
    lines += [f"- Manter {h['tag']} ({_pct(h['vs'])}, {h['posts']} publicações)." for h in up[:3]] or [
        "- Ainda não há hashtags com dados suficientes (mínimo 2 publicações cada)."]
    lines += [f"- Rever {h['tag']} ({_pct(h['vs'])})." for h in down[:2]]
    lines += ["", "**Próximas 3 experiências**",
              "- Repetir o formato da melhor publicação com um tema diferente.",
              "- Publicar no melhor dia identificado durante 3 semanas e comparar.",
              "- Testar uma publicação mais curta com uma pergunta no fim.",
              "", "_Modo de demonstração: análise feita com regras fixas a partir dos números, sem IA._"]
    return "\n".join(lines)


# --- Média e agente de conversa -----------------------------------------------------------------------

def _sentences(text: str) -> list[str]:
    import re

    parts = [s.strip(" -•\t") for s in re.split(r"(?<=[.!?])\s+|\n+", text or "") if s.strip()]
    return [p for p in parts if not p.startswith("#") and len(p) > 12]


def _short(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip(" ,;:") + "…"


def media_card(v: Vars) -> dict[str, Any]:
    sentences = _sentences(v.get("text", ""))
    title = _short(sentences[0], 90) if sentences else "Uma ideia para levar desta publicação"
    template = v.get("template") or ("tips" if len(sentences) >= 4 else "statement")
    if template == "number":
        template = "statement"  # sem número fornecido, o modo de demonstração nunca inventa um
    if template == "tips":
        return {"template": "tips", "title": title, "lines": [_short(s, 70) for s in sentences[1:5]], "highlight": ""}
    if template == "quote":
        return {"template": "quote", "title": title, "lines": [v.get("company") or ""], "highlight": ""}
    subtitle = [_short(sentences[1], 70)] if len(sentences) > 1 else []
    return {"template": "statement", "title": title, "lines": subtitle, "highlight": ""}


def media_carousel(v: Vars) -> dict[str, Any]:
    count = int(v.get("slides") or 5)
    sentences = _sentences(v.get("text", "")) or ["Ideias práticas para começar"]
    slides = [{"title": _short(sentences[0], 60), "body": "Um guia rápido em poucos passos"}]
    for i, sentence in enumerate(sentences[1:count - 1], start=1):
        slides.append({"title": f"Passo {i}", "body": _short(sentence, 220)})
    while len(slides) < count - 1:
        slides.append({"title": f"Passo {len(slides)}", "body": "Acrescenta aqui um ponto concreto da tua experiência."})
    slides.append({"title": "E na tua empresa?", "body": "Conta nos comentários como fazes. Segue o perfil para mais."})
    return {"slides": slides[:count]}


def media_poll(v: Vars) -> dict[str, Any]:
    services = _services(v)
    options = [_short(s, 30) for s in services[:3]] + ["Outro tema"]
    return {"question": _short("Que tema gostaria de ver tratado nas próximas publicações?", 140),
            "options": list(dict.fromkeys(options))[:4], "duration": "SEVEN_DAYS"}


def agent_turn(v: Vars) -> dict[str, Any]:
    message = " ".join(str(v.get("message", "")).split())
    lowered = message.lower()
    history = v.get("history") or []
    if len(message.split()) < 4 and not history:
        return {"reply": "Olá! Sou o agente de conteúdos (modo de demonstração: respostas predefinidas, sem IA). "
                         "Sobre que tema queres publicar e qual é o objetivo — mostrar experiência, gerar "
                         "conversas com clientes ou atrair oportunidades de trabalho?", "proposal": None}
    topic = _short(message.rstrip("?.!"), 120)
    text = (f"{topic[:1].upper()}{topic[1:]}.\n\nNa prática, o mais importante é começar por um passo pequeno e "
            "medir o efeito antes de avançar.\n\nComo está a abordar este tema na sua organização?")
    proposal: dict[str, Any] = {"title": _short(topic, 120), "text": text, "media": "card", "card": None,
                                "carousel": None, "poll": None}
    if "sondagem" in lowered or "pergunta" in lowered:
        proposal.update(media="poll", poll=media_poll(v))
    elif "carrossel" in lowered or "passo" in lowered or "guia" in lowered:
        proposal.update(media="carousel", carousel=media_carousel({**v, "text": text, "slides": 5}))
    elif "vídeo" in lowered or "video" in lowered:
        proposal.update(media="video")
    else:
        proposal["card"] = media_card({**v, "text": text, "template": "statement"})
    reply = ("Preparei uma proposta com base no que disseste (modo de demonstração: texto predefinido, sem IA). "
             "Revê o texto, ajusta a média se quiseres e decide se guardas no calendário ou publicas.")
    stats = v.get("stats") or {}
    if stats.get("weekdays"):
        reply += f" Segundo as tuas estatísticas, {stats['weekdays'][0]['day']} tem tido melhor desempenho."
    return {"reply": reply, "proposal": proposal}


RESPONDERS: dict[str, Callable[[Vars], Any]] = {
    "media.card": media_card,
    "media.carousel": media_carousel,
    "media.poll": media_poll,
    "agent.turn": agent_turn,
    "insights.plan": insights_plan,
    "insights.performance": insights_performance,
    "strategy.generate": strategy,
    "content.generate": content_generate,
    "content.alternatives": content_alternatives,
    "content.transform": content_transform,
    "content.hashtags": content_hashtags,
    "message.generate": message_generate,
    "message.alternatives": message_alternatives,
    "message.transform": message_transform,
    "scoring.explain": scoring_explain,
    "assistant.answer": assistant_answer,
}
