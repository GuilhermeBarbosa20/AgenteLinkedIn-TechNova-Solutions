"""Funções puras de normalização de texto usadas na deteção de duplicados e no Lead Scoring."""

from __future__ import annotations

import re
import unicodedata

_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_DOMAIN_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}$")
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

COMPANY_SUFFIXES: set[str] = {
    "lda",
    "limitada",
    "sa",
    "unipessoal",
    "sgps",
    "ltd",
    "ltda",
    "inc",
    "crl",
    "slu",
    "sl",
}

STOPWORDS_PT: set[str] = {
    "a", "ao", "aos", "as", "com", "como", "da", "das", "de", "do", "dos", "e", "em", "entre",
    "na", "nas", "no", "nos", "o", "os", "ou", "para", "pela", "pelas", "pelo", "pelos", "por",
    "que", "se", "sem", "sua", "suas", "seu", "seus", "um", "uma", "uns", "umas", "mais", "muito",
    "muita", "pouco", "pouca", "falta", "ter", "tem", "sao", "esta", "estao", "isso", "este",
    "essa", "esse", "nao", "sim", "ja", "ainda", "tambem", "sobre", "cada", "todo", "toda",
    "todos", "todas", "outro", "outra", "outros", "outras", "empresa", "empresas", "cliente",
    "clientes", "processo", "processos", "dificuldade", "dificuldades", "necessidade",
    "necessidades", "problema", "problemas", "existe", "existem", "atual", "atuais", "precisa",
    "precisam", "quer", "querem", "pretende", "pretendem", "area", "areas", "nivel", "forma",
}


def strip_accents(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize(value: str | None) -> str:
    """Minúsculas, sem acentos e com qualquer pontuação reduzida a um espaço."""
    if not value:
        return ""
    return _NON_ALNUM.sub(" ", strip_accents(value).lower()).strip()


def normalize_company_name(name: str | None) -> str:
    """Normaliza o nome de uma empresa, removendo sufixos jurídicos (Lda., S.A., ...)."""
    text = normalize(name)
    # "s a" e "s l" resultam de "S.A." e "S.L." depois de normalizados
    text = re.sub(r"\bs a\b", "sa", text)
    text = re.sub(r"\bs l\b", "sl", text)
    tokens = text.split()
    while tokens and tokens[-1] in COMPANY_SUFFIXES:
        tokens.pop()
    return " ".join(tokens)


def extract_domain(website: str | None) -> str | None:
    """Extrai o domínio de um website. Devolve None se estiver vazio e ValueError se for inválido."""
    if website is None:
        return None
    value = website.strip().lower()
    if not value:
        return None
    value = re.sub(r"^[a-z][a-z0-9+.-]*://", "", value)
    value = re.split(r"[/?#]", value, maxsplit=1)[0]
    value = value.split("@")[-1]
    value = value.split(":")[0]
    if value.startswith("www."):
        value = value[4:]
    value = value.strip(".")
    if not _DOMAIN_RE.match(value):
        raise ValueError("Website inválido")
    return value


def keyword_stems(text: str | None, *, min_length: int = 5, stem_length: int = 5) -> set[str]:
    """Extrai radicais simples (prefixos) de palavras significativas.

    É uma heurística deliberadamente simples e explicável: "automatização" e
    "automatizar" partilham o radical "autom".
    """
    stems: set[str] = set()
    for token in normalize(text).split():
        if len(token) < min_length or token in STOPWORDS_PT or token.isdigit():
            continue
        stems.add(token[:stem_length])
    return stems


def keyword_map(text: str | None, *, min_length: int = 5, stem_length: int = 5) -> dict[str, str]:
    """Como keyword_stems, mas devolve radical -> primeira palavra original encontrada."""
    result: dict[str, str] = {}
    for word in re.findall(r"\w+", text or "", re.UNICODE):
        token = normalize(word)
        if len(token) < min_length or token in STOPWORDS_PT or token.isdigit():
            continue
        result.setdefault(token[:stem_length], word.lower())
    return result


def tokens_match(a: str, b: str, *, min_prefix: int = 5) -> bool:
    """Duas palavras correspondem se forem iguais ou se uma for prefixo da outra (ex.: diretor/diretora)."""
    if a == b:
        return True
    shorter, longer = sorted((a, b), key=len)
    return len(shorter) >= min_prefix and longer.startswith(shorter)


def remove_control_chars(value: str) -> str:
    return _CONTROL_CHARS.sub("", value)


def truncate(value: str, limit: int, suffix: str = "… [texto truncado]") -> str:
    if limit <= 0:
        return ""
    if len(value) <= limit:
        return value
    return value[: max(0, limit - len(suffix))].rstrip() + suffix


def split_list(value: str | None) -> list[str]:
    """Divide texto por linhas, ponto e vírgula ou vírgulas, eliminando vazios e repetidos."""
    if not value:
        return []
    items: list[str] = []
    seen: set[str] = set()
    for raw in re.split(r"[\n;,]", value):
        item = raw.strip()
        key = normalize(item)
        if item and key not in seen:
            seen.add(key)
            items.append(item)
    return items


def first_name(full_name: str | None) -> str:
    if not full_name:
        return ""
    return full_name.strip().split()[0]


def format_decimal(value: float, digits: int = 1) -> str:
    """Número com vírgula decimal (convenção portuguesa)."""
    return f"{value:.{digits}f}".replace(".", ",")
