"""Leitura segura dos ficheiros oficiais exportados pelo próprio utilizador no LinkedIn.

1. **Arquivo de dados** (Definições e privacidade → Privacidade dos dados → «Obter uma cópia dos seus dados»):
   ZIP com CSV como ``Profile.csv``, ``Positions.csv``, ``Skills.csv``, ``Connections.csv`` e ``Shares.csv``.
2. **Estatísticas das publicações** (Perfil → Análises → Impressões das publicações → Exportar): ficheiro XLSX.
   Como alternativa, aceita-se um CSV simples com o modelo da aplicação.

Segurança: o ZIP é lido em memória (nada é extraído para o disco, sem risco de «path traversal»), com
limites ao número de ficheiros e ao tamanho descomprimido (proteção contra «zip bombs»). Só se leem os
campos necessários; dados sensíveis do arquivo (morada, data de nascimento, emails das ligações,
mensagens) são ignorados.

Nota: o formato destes ficheiros é definido pelo LinkedIn e pode mudar. Os cabeçalhos são procurados de
forma tolerante (inglês e português) e as discrepâncias são reportadas como avisos.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime
from urllib.parse import unquote

from growth_agent.services.errors import ValidationFailed
from growth_agent.utils.text import normalize

MAX_ZIP_BYTES = 60_000_000
MAX_UNCOMPRESSED_BYTES = 200_000_000
MAX_ZIP_ENTRIES = 2_000
MAX_ANALYTICS_BYTES = 10_000_000
MAX_ROWS = 50_000

_DATE_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d %b %Y", "%d/%m/%Y", "%m/%d/%Y", "%b %Y", "%Y")
_URN_RE = re.compile(r"urn:li:(activity|share|ugcPost):(\d+)", re.IGNORECASE)


class LinkedInImportError(ValidationFailed):
    pass


@dataclass
class ExportProfile:
    first_name: str = ""
    last_name: str = ""
    headline: str = ""
    summary: str = ""
    industry: str = ""
    location: str = ""

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


@dataclass
class ExportPosition:
    company: str
    title: str
    description: str = ""
    location: str = ""
    started_on: str = ""
    finished_on: str = ""


@dataclass
class ExportConnection:
    full_name: str
    company: str = ""
    position: str = ""
    url: str = ""
    connected_on: date | None = None


@dataclass
class ExportShare:
    published_on: date | None
    url: str
    text: str

    @property
    def key(self) -> str:
        return post_key(self.url)


@dataclass
class LinkedInExport:
    profile: ExportProfile | None = None
    positions: list[ExportPosition] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    connections: list[ExportConnection] = field(default_factory=list)
    shares: list[ExportShare] = field(default_factory=list)
    files_found: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class PostMetrics:
    url: str
    published_on: date | None
    impressions: int | None = None
    engagements: int | None = None
    reactions: int | None = None
    comments: int | None = None
    shares: int | None = None
    text: str = ""

    @property
    def key(self) -> str:
        return post_key(self.url)


@dataclass
class AnalyticsImport:
    posts: list[PostMetrics] = field(default_factory=list)
    sheets_found: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


# --- Utilitários ------------------------------------------------------------------------------------

def post_key(url: str) -> str:
    """Identificador estável de uma publicação a partir do URL (ex.: «activity:7123»)."""
    match = _URN_RE.search(unquote(url or ""))
    if match:
        return f"{match.group(1).lower()}:{match.group(2)}"
    return (url or "").strip().rstrip("/").lower()


def parse_date(value: object) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def parse_int(value: object) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return int(value)
    digits = re.sub(r"[^\d]", "", str(value))
    return int(digits) if digits else None


def _key(header: str) -> str:
    return normalize(header).replace(" ", "")


def _find(row: dict[str, str], *names: str) -> str:
    for name in names:
        value = row.get(_key(name))
        if value:
            return value.strip()
    return ""


def _read_csv(text: str, required: str) -> list[dict[str, str]]:
    """Lê um CSV do LinkedIn, saltando as linhas de notas que alguns ficheiros têm antes do cabeçalho."""
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines[:20]) if _key(required) in _key(line)), None)
    if start is None:
        return []
    reader = csv.reader(io.StringIO("\n".join(lines[start:])))
    headers = [_key(h) for h in next(reader, [])]
    rows: list[dict[str, str]] = []
    for i, row in enumerate(reader):
        if i >= MAX_ROWS:
            break
        if any(cell.strip() for cell in row):
            rows.append({headers[j]: row[j] for j in range(min(len(headers), len(row)))})
    return rows


# --- Arquivo de dados (ZIP) ------------------------------------------------------------------------------

def _zip_texts(data: bytes) -> dict[str, str]:
    if not data:
        raise LinkedInImportError("O ficheiro está vazio.")
    if len(data) > MAX_ZIP_BYTES:
        raise LinkedInImportError("O ficheiro ZIP é demasiado grande (máximo 60 MB).")
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise LinkedInImportError("O ficheiro não é um ZIP válido. Carrega o ZIP enviado pelo LinkedIn.") from exc
    entries = archive.infolist()
    if len(entries) > MAX_ZIP_ENTRIES:
        raise LinkedInImportError("O ZIP tem ficheiros a mais para ser um arquivo do LinkedIn.")
    if sum(e.file_size for e in entries) > MAX_UNCOMPRESSED_BYTES:
        raise LinkedInImportError("O conteúdo descomprimido do ZIP é demasiado grande.")
    wanted = {"profile.csv", "positions.csv", "skills.csv", "connections.csv", "shares.csv"}
    texts: dict[str, str] = {}
    for entry in entries:
        name = entry.filename.replace("\\", "/").rsplit("/", 1)[-1].lower()
        if name in wanted and not entry.is_dir():
            raw = archive.read(entry)
            texts[name] = raw.decode("utf-8-sig", errors="replace")
    return texts


def parse_export_zip(data: bytes) -> LinkedInExport:
    texts = _zip_texts(data)
    if not texts:
        raise LinkedInImportError(
            "Não encontrei os ficheiros esperados (Profile.csv, Positions.csv, Skills.csv, Connections.csv ou "
            "Shares.csv). Confirma que carregaste o ZIP de «Obter uma cópia dos seus dados»."
        )
    result = LinkedInExport(files_found=sorted(texts))

    if "profile.csv" in texts:
        rows = _read_csv(texts["profile.csv"], "First Name")
        if rows:
            r = rows[0]
            result.profile = ExportProfile(
                first_name=_find(r, "First Name", "Nome próprio"),
                last_name=_find(r, "Last Name", "Apelido"),
                headline=_find(r, "Headline", "Título"),
                summary=_find(r, "Summary", "Resumo"),
                industry=_find(r, "Industry", "Setor"),
                location=_find(r, "Geo Location", "Location", "Localização"),
            )
        else:
            result.warnings.append("Profile.csv tem um formato inesperado e foi ignorado.")

    if "positions.csv" in texts:
        for r in _read_csv(texts["positions.csv"], "Company Name"):
            company, title = _find(r, "Company Name", "Empresa"), _find(r, "Title", "Cargo")
            if company or title:
                result.positions.append(ExportPosition(
                    company=company, title=title, description=_find(r, "Description", "Descrição"),
                    location=_find(r, "Location", "Localização"), started_on=_find(r, "Started On", "Início"),
                    finished_on=_find(r, "Finished On", "Fim"),
                ))

    if "skills.csv" in texts:
        result.skills = [s for s in (_find(r, "Name", "Nome") for r in _read_csv(texts["skills.csv"], "Name")) if s]

    if "connections.csv" in texts:
        for r in _read_csv(texts["connections.csv"], "First Name"):
            name = f"{_find(r, 'First Name', 'Nome próprio')} {_find(r, 'Last Name', 'Apelido')}".strip()
            if not name:
                continue
            result.connections.append(ExportConnection(
                full_name=name[:200], company=_find(r, "Company", "Empresa")[:200],
                position=_find(r, "Position", "Cargo")[:250], url=_find(r, "URL")[:300],
                connected_on=parse_date(_find(r, "Connected On", "Ligado em")),
            ))
        # O email das ligações nunca é guardado (minimização de dados).

    if "shares.csv" in texts:
        for r in _read_csv(texts["shares.csv"], "ShareLink"):
            text = _find(r, "ShareCommentary", "Comentário")
            link = _find(r, "ShareLink")
            if text or link:
                result.shares.append(ExportShare(published_on=parse_date(_find(r, "Date", "Data")),
                                                 url=link[:400], text=text[:5000]))
    return result


# --- Estatísticas das publicações (XLSX do LinkedIn ou CSV da aplicação) -----------------------------------

ANALYTICS_TEMPLATE_HEADERS = ["url", "data", "texto", "impressoes", "reacoes", "comentarios", "partilhas",
                              "interacoes"]


def _metrics_from_rows(rows: list[list[object]]) -> list[PostMetrics]:
    """Procura tabelas com «Post URL» seguidas de data e métrica (formato da folha TOP POSTS)."""
    found: dict[str, PostMetrics] = {}
    header_index = None
    blocks: list[tuple[int, int | None, int | None, str]] = []
    for r, row in enumerate(rows):
        cells = [normalize(str(c)) if c is not None else "" for c in row]
        if any(c == "post url" for c in cells):
            header_index = r
            blocks = []
            for i, c in enumerate(cells):
                if c != "post url":
                    continue
                date_col = metric_col = None
                metric = ""
                for j in range(i + 1, min(i + 4, len(cells))):
                    if "date" in cells[j] or "data" in cells[j]:
                        date_col = j
                    elif cells[j] in {"impressions", "impressoes", "engagements", "interacoes"}:
                        metric_col, metric = j, cells[j]
                blocks.append((i, date_col, metric_col, metric))
            continue
        if header_index is None:
            continue
        for url_col, date_col, metric_col, metric in blocks:
            url = str(row[url_col]).strip() if url_col < len(row) and row[url_col] else ""
            if not url.startswith("http"):
                continue
            item = found.setdefault(post_key(url), PostMetrics(url=url, published_on=None))
            if date_col is not None and date_col < len(row):
                item.published_on = item.published_on or parse_date(row[date_col])
            if metric_col is not None and metric_col < len(row):
                value = parse_int(row[metric_col])
                if metric in {"impressions", "impressoes"}:
                    item.impressions = value
                else:
                    item.engagements = value
    return list(found.values())


def _parse_xlsx(data: bytes) -> AnalyticsImport:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:  # pragma: no cover - dependência declarada em requirements.txt
        raise LinkedInImportError("Falta a biblioteca openpyxl para ler ficheiros XLSX.") from exc
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 - ficheiro corrompido ou não é XLSX
        raise LinkedInImportError("Não foi possível ler o ficheiro XLSX. Confirma que é a exportação do LinkedIn.") from exc
    result = AnalyticsImport(sheets_found=list(workbook.sheetnames))
    for sheet in workbook.worksheets:
        rows = [list(r) for _, r in zip(range(MAX_ROWS), sheet.iter_rows(values_only=True), strict=False)]
        result.posts.extend(_metrics_from_rows(rows))
    workbook.close()
    if not result.posts:
        result.warnings.append(
            "Não encontrei a tabela de publicações (colunas «Post URL», «Post publish date» e «Impressions» ou "
            "«Engagements»). O LinkedIn pode ter mudado o formato; usa o modelo CSV como alternativa."
        )
    return result


def _parse_metrics_csv(data: bytes) -> AnalyticsImport:
    text = data.decode("utf-8-sig", errors="replace")
    delimiter = ";" if text.splitlines()[0].count(";") >= text.splitlines()[0].count(",") else ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    headers = [_key(h) for h in next(reader, [])]
    if "url" not in headers:
        raise LinkedInImportError("O CSV de estatísticas tem de ter, pelo menos, a coluna «url».")
    result = AnalyticsImport(sheets_found=["CSV"])
    for i, row in enumerate(reader):
        if i >= MAX_ROWS:
            break
        r = {headers[j]: row[j] for j in range(min(len(headers), len(row)))}
        url = r.get("url", "").strip()
        if not url:
            continue
        result.posts.append(PostMetrics(
            url=url, published_on=parse_date(r.get("data", "")), impressions=parse_int(r.get("impressoes")),
            engagements=parse_int(r.get("interacoes")), reactions=parse_int(r.get("reacoes")),
            comments=parse_int(r.get("comentarios")), shares=parse_int(r.get("partilhas")),
            text=(r.get("texto") or "")[:5000],
        ))
    return result


def parse_analytics_file(data: bytes, filename: str) -> AnalyticsImport:
    if not data:
        raise LinkedInImportError("O ficheiro está vazio.")
    if len(data) > MAX_ANALYTICS_BYTES:
        raise LinkedInImportError("O ficheiro de estatísticas é demasiado grande (máximo 10 MB).")
    name = filename.lower()
    if name.endswith(".xlsx"):
        return _parse_xlsx(data)
    if name.endswith(".csv"):
        return _parse_metrics_csv(data)
    raise LinkedInImportError("Formato não suportado: usa o XLSX exportado pelo LinkedIn ou o modelo CSV.")


def analytics_template_csv() -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(ANALYTICS_TEMPLATE_HEADERS)
    writer.writerow(["https://www.linkedin.com/feed/update/urn:li:activity:0000000000000000000/", "2026-11-10",
                     "Texto da publicação (opcional)", "1200", "35", "6", "2", "48"])
    return buffer.getvalue().encode("utf-8-sig")
