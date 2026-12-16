"""Prompts de média: texto para gráficos, diapositivos de carrossel e sondagens.

A IA só escreve o texto; o desenho é feito pela aplicação (``media/cards.py``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from growth_agent.ai.base import AIRequest
from growth_agent.ai.guard import data_block
from growth_agent.ai.prompts.common import profile_block, profile_variables, system_prompt

VERSION_CARD = "card-v1"
VERSION_CAROUSEL = "carousel-v1"
VERSION_POLL = "poll-v1"

ROLE = ("És um designer de conteúdo para o LinkedIn. Transformas ideias em textos muito curtos e claros para "
        "imagens, diapositivos e sondagens, sem acrescentar factos.")

MEDIA_RULES = (
    "Regras: usa apenas ideias presentes no texto ou no perfil; não acrescentes números, percentagens, clientes ou "
    "resultados. Frases curtas, sem hashtags, sem emojis e sem Markdown."
)


def build_card(profile: Mapping[str, Any], text: str, *, template: str = "", field_limit: int = 4000) -> AIRequest:
    hint = f"Usa o modelo «{template}»." if template else "Escolhe o modelo mais adequado."
    prompt = "\n\n".join([
        profile_block(profile, field_limit * 2),
        data_block("publicacao", text, field_limit),
        "Cria o texto de UMA imagem quadrada para acompanhar esta publicação. Modelos: «quote» (uma frase forte "
        "da publicação, em «title»; em «lines» o nome do autor), «tips» (título + 3 a 5 dicas curtas em «lines»), "
        "«number» (só se a publicação tiver um número explícito: o número em «highlight» e a explicação em "
        "«title»), «statement» (uma frase de destaque em «title» e, opcionalmente, um subtítulo em «lines»). "
        f"{hint} Título até 90 caracteres; cada linha até 70.",
        MEDIA_RULES,
        'Devolve JSON: {"template": "...", "title": "...", "lines": ["..."], "highlight": ""}.',
    ])
    return AIRequest(task="media.card", prompt_version=VERSION_CARD, system=system_prompt(ROLE), prompt=prompt,
                     variables={**profile_variables(profile), "text": text, "template": template},
                     temperature=0.4, max_output_tokens=600)


def build_carousel(profile: Mapping[str, Any], text: str, *, slides: int = 5, field_limit: int = 4000) -> AIRequest:
    slides = max(3, min(8, slides))
    prompt = "\n\n".join([
        profile_block(profile, field_limit * 2),
        data_block("publicacao", text, field_limit),
        f"Cria um carrossel (documento PDF) com exatamente {slides} diapositivos a partir desta publicação. O "
        "primeiro é a capa (título forte e um subtítulo curto em «body»); os seguintes desenvolvem um ponto cada "
        "(título até 60 caracteres, texto até 220); o último resume e convida a comentar ou a seguir o perfil.",
        MEDIA_RULES,
        'Devolve JSON: {"slides": [{"title": "...", "body": "..."}]}.',
    ])
    return AIRequest(task="media.carousel", prompt_version=VERSION_CAROUSEL, system=system_prompt(ROLE),
                     prompt=prompt, variables={**profile_variables(profile), "text": text, "slides": slides},
                     temperature=0.4, max_output_tokens=1500)


def build_poll(profile: Mapping[str, Any], text: str, *, field_limit: int = 4000) -> AIRequest:
    prompt = "\n\n".join([
        profile_block(profile, field_limit * 2),
        data_block("tema_ou_publicacao", text, field_limit),
        "Cria uma sondagem do LinkedIn útil para conhecer o público deste perfil: «question» até 140 caracteres, "
        "2 a 4 «options» com até 30 caracteres cada (curtas e mutuamente exclusivas) e «duration» (ONE_DAY, "
        "THREE_DAYS, SEVEN_DAYS ou FOURTEEN_DAYS). Não perguntes opiniões políticas, saúde ou outros dados "
        "sensíveis (regra do LinkedIn).",
        MEDIA_RULES,
        'Devolve JSON: {"question": "...", "options": ["..."], "duration": "SEVEN_DAYS"}.',
    ])
    return AIRequest(task="media.poll", prompt_version=VERSION_POLL, system=system_prompt(ROLE), prompt=prompt,
                     variables={**profile_variables(profile), "text": text}, temperature=0.5, max_output_tokens=400)
