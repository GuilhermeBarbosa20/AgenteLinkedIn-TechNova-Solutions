"""Importação e exportação segura de potenciais clientes em CSV.

Decisão técnica: a leitura usa o módulo ``csv`` da biblioteca padrão em vez do Pandas,
para controlar com precisão a codificação, o separador e o número de linha de cada erro.
O Pandas é usado na interface para apresentar e filtrar os dados.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

from pydantic import ValidationError

from growth_agent.schemas.inputs import PROSPECT_LABELS, ProspectIn
from growth_agent.services.errors import ValidationFailed, translate_validation_error
from growth_agent.utils.text import extract_domain, format_decimal, normalize, normalize_company_name

ENCODINGS = ("utf-8-sig", "cp1252")
DELIMITERS = (";", ",", "\t")

HEADER_SYNONYMS: dict[str, list[str]] = {
    "company_name": ["empresa", "nome da empresa", "nome empresa", "company", "company name", "organizacao",
                     "organization", "nome"],
    "sector": ["setor", "sector", "industria", "industry", "setor de atividade", "area de atividade", "atividade"],
    "location": ["localizacao", "local", "cidade", "distrito", "regiao", "location", "city", "region", "concelho",
                 "morada"],
    "size_raw": ["dimensao", "tamanho", "colaboradores", "n colaboradores", "numero de colaboradores",
                 "funcionarios", "size", "employees", "company size", "trabalhadores"],
    "website": ["website", "site", "url", "web", "pagina web", "sitio web", "site web"],
    "contact_name": ["contacto", "nome do contacto", "nome contacto", "contact", "contact name", "pessoa de contacto",
                     "contato"],
    "contact_role": ["cargo", "funcao", "role", "title", "job title", "cargo do contacto", "position", "posicao"],
    "description": ["descricao", "descricao da empresa", "description", "sobre", "about"],
    "needs": ["necessidades", "necessidades identificadas", "needs", "dores", "problemas", "pain points",
              "desafios"],
    "notes": ["notas", "notas comerciais", "observacoes", "notes", "comentarios", "obs"],
}

# Colunas com dados pessoais desnecessários: a aplicação não envia mensagens, por isso não os guarda.
SENSITIVE_HEADERS = {"email", "e mail", "correio eletronico", "telefone", "telemovel", "phone", "mobile",
                     "telefone pessoal", "nif", "morada pessoal", "data de nascimento", "linkedin", "perfil linkedin"}

TEMPLATE_HEADERS = ["empresa", "setor", "localizacao", "dimensao", "website", "contacto", "cargo", "descricao",
                    "necessidades", "notas"]

EXPORT_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


class CSVImportError(ValidationFailed):
    """Erro que impede a leitura do ficheiro como um todo."""


@dataclass
class RowIssue:
    line: int
    company: str
    message: str


@dataclass
class ImportPreview:
    encoding: str
    delimiter: str
    total_rows: int
    valid: list[tuple[int, ProspectIn]] = field(default_factory=list)
    errors: list[RowIssue] = field(default_factory=list)
    duplicates: list[RowIssue] = field(default_factory=list)
    empty_rows: int = 0
    mapped_columns: dict[str, str] = field(default_factory=dict)
    ignored_columns: list[str] = field(default_factory=list)
    sensitive_columns: list[str] = field(default_factory=list)

    @property
    def can_import(self) -> bool:
        return bool(self.valid)


def _decode(data: bytes) -> tuple[str, str]:
    for encoding in ENCODINGS:
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise CSVImportError(
        "Não foi possível ler o ficheiro: a codificação não é reconhecida. "
        "Guarda-o como «CSV UTF-8» no Excel e tenta novamente."
    )


def _detect_delimiter(text: str) -> str:
    sample = "\n".join(text.splitlines()[:10])
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters="".join(DELIMITERS))
        return dialect.delimiter
    except csv.Error:
        header = text.splitlines()[0] if text.splitlines() else ""
        counts = {d: header.count(d) for d in DELIMITERS}
        best = max(counts, key=counts.get)
        return best if counts[best] > 0 else ","


def map_headers(headers: list[str]) -> tuple[dict[int, str], dict[str, str], list[str], list[str]]:
    """Devolve (índice→campo, campo→cabeçalho original, colunas ignoradas, colunas sensíveis ignoradas)."""
    lookup = {normalize(syn): fieldname for fieldname, syns in HEADER_SYNONYMS.items() for syn in syns}
    lookup.update({normalize(k): k for k in HEADER_SYNONYMS})
    index_map: dict[int, str] = {}
    mapped: dict[str, str] = {}
    ignored: list[str] = []
    sensitive: list[str] = []
    for idx, header in enumerate(headers):
        key = normalize(header)
        if not key:
            continue
        if key in SENSITIVE_HEADERS:
            sensitive.append(header.strip())
            continue
        fieldname = lookup.get(key)
        if fieldname is None:
            ignored.append(header.strip())
            continue
        if fieldname in mapped:
            raise CSVImportError(
                f"As colunas «{mapped[fieldname]}» e «{header.strip()}» referem-se ao mesmo campo "
                f"(«{PROSPECT_LABELS[fieldname]}»). Mantém apenas uma."
            )
        index_map[idx] = fieldname
        mapped[fieldname] = header.strip()
    return index_map, mapped, ignored, sensitive


def parse_prospects_csv(
    data: bytes,
    *,
    max_bytes: int,
    max_rows: int,
    existing_names: set[str] | None = None,
    existing_domains: set[str] | None = None,
) -> ImportPreview:
    """Lê, valida e pré-visualiza um CSV sem gravar nada."""
    if not data or not data.strip():
        raise CSVImportError("O ficheiro está vazio.")
    if len(data) > max_bytes:
        raise CSVImportError(
            f"O ficheiro tem {format_decimal(len(data) / 1_000_000)} MB e o limite é "
            f"{format_decimal(max_bytes / 1_000_000)} MB."
        )
    if b"\x00" in data[:4096]:
        raise CSVImportError("O ficheiro não parece ser um CSV de texto (contém dados binários).")

    text, encoding = _decode(data)
    delimiter = _detect_delimiter(text)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    try:
        rows = list(reader)
    except csv.Error as exc:
        raise CSVImportError("O ficheiro tem uma estrutura CSV inválida (aspas por fechar ou linhas danificadas).") from exc

    if not rows or not any(cell.strip() for cell in rows[0]):
        raise CSVImportError("O ficheiro não tem cabeçalhos na primeira linha.")
    headers = rows[0]
    index_map, mapped, ignored, sensitive = map_headers(headers)
    if "company_name" not in mapped:
        raise CSVImportError(
            "Falta a coluna obrigatória com o nome da empresa (por exemplo, «empresa»). "
            "Descarrega o modelo CSV para ver os cabeçalhos esperados."
        )

    data_rows = rows[1:]
    non_empty = [(i, r) for i, r in enumerate(data_rows, start=2) if any(cell.strip() for cell in r)]
    if not non_empty:
        raise CSVImportError("O ficheiro só tem cabeçalhos: não há linhas de dados para importar.")
    if len(non_empty) > max_rows:
        raise CSVImportError(f"O ficheiro tem {len(non_empty)} linhas de dados e o limite é {max_rows}.")

    preview = ImportPreview(
        encoding="UTF-8" if encoding == "utf-8-sig" else "Windows-1252",
        delimiter=delimiter,
        total_rows=len(non_empty),
        empty_rows=len(data_rows) - len(non_empty),
        mapped_columns=mapped,
        ignored_columns=ignored,
        sensitive_columns=sensitive,
    )
    seen_names = set(existing_names or set())
    seen_domains = set(existing_domains or set())
    file_names: set[str] = set()
    file_domains: set[str] = set()

    for line, row in non_empty:
        values = {fieldname: row[idx].strip() if idx < len(row) else "" for idx, fieldname in index_map.items()}
        company = values.get("company_name", "")
        try:
            prospect = ProspectIn(**values)
        except ValidationError as exc:
            message = " ".join(translate_validation_error(exc, PROSPECT_LABELS).messages)
            preview.errors.append(RowIssue(line, company or "(sem nome)", message))
            continue
        name_key = normalize_company_name(prospect.company_name)
        domain = extract_domain(prospect.website) if prospect.website else None
        if name_key in file_names or (domain and domain in file_domains):
            preview.duplicates.append(RowIssue(line, prospect.company_name, "Repetida neste ficheiro."))
            continue
        if name_key in seen_names or (domain and domain in seen_domains):
            preview.duplicates.append(RowIssue(line, prospect.company_name, "Já existe na base de dados."))
            continue
        file_names.add(name_key)
        if domain:
            file_domains.add(domain)
        preview.valid.append((line, prospect))
    return preview


def build_template_csv() -> bytes:
    """Modelo vazio, com um exemplo fictício, em UTF-8 com BOM e ';' (compatível com o Excel em PT)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(TEMPLATE_HEADERS)
    writer.writerow([
        "Empresa Exemplo, Lda. (fictícia)", "Indústria transformadora", "Aveiro", "45",
        "www.empresa-exemplo.example", "Nome Apelido", "Diretor de Operações",
        "Breve descrição da atividade", "Necessidades identificadas pela equipa comercial",
        "Notas internas",
    ])
    return buffer.getvalue().encode("utf-8-sig")


def sanitize_cell(value: object) -> object:
    """Protege contra injeção de fórmulas ao abrir o ficheiro no Excel ou no LibreOffice."""
    if isinstance(value, str) and value.startswith(EXPORT_FORMULA_PREFIXES):
        return "'" + value
    return value


def build_export_csv(headers: list[str], rows: list[list[object]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow([sanitize_cell(h) for h in headers])
    for row in rows:
        writer.writerow([sanitize_cell(v) for v in row])
    return buffer.getvalue().encode("utf-8-sig")
