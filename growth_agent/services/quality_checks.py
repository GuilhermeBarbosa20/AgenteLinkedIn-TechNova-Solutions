"""Verificações determinísticas aplicadas aos textos gerados (avisos, nunca bloqueios)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from growth_agent.utils.text import normalize

_NUMBER_RE = re.compile(r"(?<![\w#])(\d+(?:[.,]\d+)*)(\s?%|\s?€|\s?x\b)?", re.UNICODE)
_DURATION_RE = re.compile(r"\d+\s*(?:minutos|min)\b", re.IGNORECASE)
_LIST_MARKER_RE = re.compile(r"^\s*(?:slide\s*)?\d{1,2}\s*[.)/:\-–]", re.IGNORECASE | re.MULTILINE)
_HASHTAG_RE = re.compile(r"(?<!\w)#\w+", re.UNICODE)
_EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\U00002B00-\U00002BFF]",
    re.UNICODE,
)

PTBR_TERMS: dict[str, str] = {
    "você": "o senhor / a sua empresa (ou tratamento impessoal)",
    "vocês": "as vossas empresas / a vossa equipa",
    "usuário": "utilizador",
    "usuários": "utilizadores",
    "equipe": "equipa",
    "equipes": "equipas",
    "contato": "contacto",
    "contatos": "contactos",
    "contatar": "contactar",
    "registro": "registo",
    "registrar": "registar",
    "planilha": "folha de cálculo",
    "planilhas": "folhas de cálculo",
    "tela": "ecrã",
    "celular": "telemóvel",
    "a gente": "nós",
    "gerenciar": "gerir",
    "gerenciamento": "gestão",
    "treinamento": "formação",
    "aplicativo": "aplicação",
    "econômico": "económico",
    "econômica": "económica",
    "ônibus": "autocarro",
    "time de": "equipa de",
    "fato de que": "facto de que",
    "de fato": "de facto",
    "projeto piloto": "projeto-piloto",
    "compartilhar": "partilhar",
    "compartilhe": "partilhe",
    "compartilhamos": "partilhamos",
    "compartilhamento": "partilha",
    "compartilhamentos": "partilhas",
    "engajamento": "interação / envolvimento",
    "conscientizar": "sensibilizar",
    "cases": "casos",
}

# Palavras inglesas frequentes: três ou mais no mesmo texto indicam frases em inglês.
ENGLISH_WORDS = {"the", "and", "of", "to", "with", "for", "your", "our", "is", "are", "reaching", "increasing",
                 "brand", "awareness", "audience", "engagement", "leads", "growth", "business", "customers"}

# Ofertas e garantias que só podem aparecer se constarem dos dados fornecidos.
OFFER_TERMS: list[str] = ["gratuito", "gratuita", "gratuitos", "gratuitas", "grátis", "sem custos", "desconto",
                          "descontos", "garantimos", "garantia", "garantido", "garantida", "oferta especial"]

_SENDER_RE = re.compile(
    r"\b(?:[Ss]ou|[Cc]hamo-me)\s+(?:o|a)\s+([A-ZÁÉÍÓÚÂÊÔÃÕ][a-záéíóúâêôãõç]+)", re.UNICODE)

_GERUND_RE = re.compile(
    r"\b(estou|estamos|está|estão|estava|estavam|estive|ficamos|continuamos|continua|seguimos|vamos estar|"
    r"vou estar|estaremos)\s+(\w+ndo)\b",
    re.IGNORECASE | re.UNICODE,
)

FAMILIARITY_PHRASES: list[str] = [
    "como falámos",
    "como falamos",
    "conforme falámos",
    "conforme combinado",
    "como combinado",
    "como combinámos",
    "na sequência da nossa conversa",
    "no seguimento da nossa conversa",
    "no seguimento da nossa reunião",
    "na sequência da nossa reunião",
    "foi um prazer conhecê-lo",
    "foi um prazer conhecê-la",
    "foi um prazer conhecer",
    "tal como conversámos",
    "conforme conversámos",
    "como lhe disse",
    "como já sabe",
    "da última vez que falámos",
    "voltando à nossa conversa",
    "lembro-me de",
    "como prometido",
    "que mencionou",
    "como mencionou",
    "conforme mencionou",
    "que referiu",
    "como referiu",
    "conforme referiu",
    "que nos disse",
    "como nos disse",
    "que nos contou",
]


@dataclass
class QualityWarning:
    kind: str
    message: str


@dataclass
class QualityReport:
    warnings: list[QualityWarning] = field(default_factory=list)
    characters: int = 0
    hashtags: int = 0
    emojis: int = 0

    @property
    def ok(self) -> bool:
        return not self.warnings


def _canonical_number(raw: str) -> str:
    return raw.replace(".", "").replace(",", "").lstrip("0") or "0"


def unsupported_numbers(text: str, context: str) -> list[str]:
    """Números do texto que não aparecem nos dados fornecidos (possíveis factos inventados)."""
    without_markers = _DURATION_RE.sub(" ", _LIST_MARKER_RE.sub(" ", text))
    without_tags = _HASHTAG_RE.sub(" ", without_markers)
    context_numbers = {_canonical_number(m.group(1)) for m in _NUMBER_RE.finditer(context or "")}
    found: list[str] = []
    for match in _NUMBER_RE.finditer(without_tags):
        number = match.group(1)
        suffix = (match.group(2) or "").strip()
        canonical = _canonical_number(number)
        if canonical in context_numbers:
            continue
        # Inteiros pequenos sem unidade ("3 passos", "5 dicas") são estruturais, não factos.
        if not suffix and number.isdigit() and int(number) <= 10:
            continue
        token = f"{number}{suffix}"
        if token not in found:
            found.append(token)
    return found


def ptbr_terms(text: str) -> list[tuple[str, str]]:
    lowered = text.lower()
    hits: list[tuple[str, str]] = []
    for term, suggestion in PTBR_TERMS.items():
        if re.search(rf"(?<!\w){re.escape(term)}(?!\w)", lowered, re.UNICODE):
            hits.append((term, suggestion))
    for match in _GERUND_RE.finditer(text):
        phrase = match.group(0)
        hits.append((phrase, "estar a + infinitivo (ex.: «estamos a fazer»)"))
    return hits


def false_familiarity(text: str) -> list[str]:
    lowered = normalize(text)
    found: dict[str, str] = {}
    for phrase in FAMILIARITY_PHRASES:
        key = normalize(phrase)
        if key in lowered and key not in found:
            found[key] = phrase
    return list(found.values())


_PLACEHOLDER_RE = re.compile(r"\bXYZ\b|\[[^\]\n]{1,40}\]|<[^>\n]{1,40}>|\bEmpresa X\b|\bNome Apelido\b")


def placeholders(text: str) -> list[str]:
    """Marcadores que o modelo deixou por preencher (ex.: «XYZ», «[Nome]», «<empresa>»)."""
    return list(dict.fromkeys(_PLACEHOLDER_RE.findall(text)))


def english_words(text: str) -> list[str]:
    tokens = re.findall(r"[a-z]+", text.lower())
    found = sorted({t for t in tokens if t in ENGLISH_WORDS})
    return found if sum(1 for t in tokens if t in ENGLISH_WORDS) >= 3 else []


def unsupported_offers(text: str, context: str) -> list[str]:
    """Ofertas ou garantias no texto que não constam dos dados fornecidos (ex.: «gratuito»)."""
    lowered, ctx = normalize(text), normalize(context)
    found: list[str] = []
    for term in OFFER_TERMS:
        key = normalize(term)
        if re.search(rf"\b{re.escape(key)}\b", lowered) and not re.search(rf"\b{re.escape(key)}\b", ctx):
            found.append(term)
    return found


def invented_sender(text: str, context: str) -> list[str]:
    """Nomes próprios usados como remetente («Sou a Ana…») que não constam dos dados."""
    ctx = normalize(context)
    return [name for name in _SENDER_RE.findall(text) if normalize(name) not in ctx.split()]


def _common_checks(report: QualityReport, text: str, context: str) -> None:
    marks = [m for m in placeholders(text) if m not in context]
    if marks:
        report.warnings.append(QualityWarning(
            "placeholder", "O texto tem marcadores por preencher: " + ", ".join(f"«{m}»" for m in marks)
            + ". Substitui-os ou retira-os."))
    offers = unsupported_offers(text, context)
    if offers:
        report.warnings.append(QualityWarning(
            "offers", "Oferta ou garantia que não consta do perfil: " + ", ".join(f"«{o}»" for o in offers)
            + ". Confirma antes de usar.",
        ))
    english = english_words(text)
    if english:
        report.warnings.append(QualityWarning(
            "english", "O texto parece ter frases em inglês (" + ", ".join(english[:6]) + "). Revê a língua."
        ))


def check_strategy(text: str, *, context: str) -> QualityReport:
    """Verificações para a estratégia (texto completo das recomendações)."""
    report = QualityReport(characters=len(text))
    for term, suggestion in ptbr_terms(text)[:8]:
        report.warnings.append(QualityWarning("ptbr", f"«{term}» é típico do português do Brasil. Sugestão: {suggestion}."))
    english = english_words(text)
    if english:
        report.warnings.append(QualityWarning(
            "english", "Há frases em inglês (" + ", ".join(english[:6]) + "). Revê a língua."))
    numbers = unsupported_numbers(text, context)
    if numbers:
        report.warnings.append(QualityWarning(
            "numbers", "Confirma a origem destes valores (não constam do perfil): " + ", ".join(numbers[:8])))
    return report


def check_post(text: str, *, context: str, char_limit: int, max_hashtags: int) -> QualityReport:
    report = QualityReport(
        characters=len(text),
        hashtags=len(_HASHTAG_RE.findall(text)),
        emojis=len(_EMOJI_RE.findall(text)),
    )
    numbers = unsupported_numbers(text, context)
    if numbers:
        report.warnings.append(QualityWarning(
            "numbers",
            "Confirma a origem destes valores antes de publicar (não constam dos dados fornecidos): "
            + ", ".join(numbers[:8]),
        ))
    for term, suggestion in ptbr_terms(text)[:8]:
        report.warnings.append(QualityWarning("ptbr", f"«{term}» é típico do português do Brasil. Sugestão: {suggestion}."))
    if report.hashtags > max_hashtags:
        report.warnings.append(QualityWarning(
            "hashtags", f"Tem {report.hashtags} hashtags; o máximo recomendado nas Definições é {max_hashtags}."
        ))
    _common_checks(report, text, context)
    if re.search(r"\*\*|__|^#{1,6}\s", text, re.MULTILINE):
        report.warnings.append(QualityWarning(
            "markdown", "O texto tem formatação Markdown (ex.: **negrito**) que o LinkedIn não interpreta: retira os "
            "asteriscos e cardinais antes de publicar."))
    if report.emojis > 5:
        report.warnings.append(QualityWarning("emojis", f"Tem {report.emojis} emojis; considera reduzir para manter um tom profissional."))
    if report.characters > char_limit:
        report.warnings.append(QualityWarning(
            "length", f"Tem {report.characters} caracteres; o limite configurado é {char_limit}."
        ))
    return report


def check_message(text: str, *, context: str, char_limit: int, has_contact_history: bool) -> QualityReport:
    report = QualityReport(characters=len(text), emojis=len(_EMOJI_RE.findall(text)))
    if re.search(r"\*\*|__", text):
        report.warnings.append(QualityWarning(
            "markdown", "A mensagem tem formatação Markdown (ex.: **negrito**) que o LinkedIn não interpreta: retira "
            "os asteriscos."))
    if not has_contact_history:
        phrases = false_familiarity(text)
        if phrases:
            report.warnings.append(QualityWarning(
                "familiarity",
                "Não há interações registadas com esta empresa, mas o texto sugere um contacto anterior: "
                + ", ".join(f"«{p}»" for p in phrases) + ". Remove estas expressões.",
            ))
    for name in invented_sender(text, context):
        report.warnings.append(QualityWarning(
            "sender", f"A mensagem apresenta um remetente com nome próprio («{name}») que não consta dos dados. "
            "Substitui pelo teu nome ou retira-o."))
    _common_checks(report, text, context)
    numbers = unsupported_numbers(text, context)
    if numbers:
        report.warnings.append(QualityWarning(
            "numbers",
            "Confirma estes valores (não constam dos dados fornecidos): " + ", ".join(numbers[:8]),
        ))
    for term, suggestion in ptbr_terms(text)[:6]:
        report.warnings.append(QualityWarning("ptbr", f"«{term}» é típico do português do Brasil. Sugestão: {suggestion}."))
    if report.characters > char_limit:
        report.warnings.append(QualityWarning(
            "length", f"Tem {report.characters} caracteres; o limite configurado é {char_limit}."
        ))
    return report
