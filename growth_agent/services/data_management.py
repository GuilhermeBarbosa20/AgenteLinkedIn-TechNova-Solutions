"""Exportação e eliminação de dados do espaço ativo."""

from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import date, datetime
from typing import Any

from sqlalchemy import delete, inspect, select

from growth_agent.db import Database
from growth_agent.db.models import ALL_MODELS, Base
from growth_agent.services.csv_import import sanitize_cell
from growth_agent.utils.dates import utcnow


def _serialize(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def _rows(db: Database, model: type[Base]) -> list[dict[str, Any]]:
    columns = [c.key for c in inspect(model).mapper.column_attrs]
    with db.session() as s:
        return [{c: _serialize(getattr(obj, c)) for c in columns} for obj in s.scalars(select(model))]


def export_json(db: Database, workspace_label: str) -> bytes:
    payload = {
        "exported_at": utcnow().isoformat(),
        "workspace": workspace_label,
        "schema_version": db.schema_version,
        "tables": {model.__tablename__: _rows(db, model) for model in ALL_MODELS},
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


def export_csv_zip(db: Database) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for model in ALL_MODELS:
            rows = _rows(db, model)
            columns = [c.key for c in inspect(model).mapper.column_attrs]
            text = io.StringIO()
            writer = csv.writer(text, delimiter=";", lineterminator="\r\n")
            writer.writerow(columns)
            for row in rows:
                writer.writerow([sanitize_cell(json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v)
                                 for v in (row[c] for c in columns)])
            archive.writestr(f"{model.__tablename__}.csv", text.getvalue().encode("utf-8-sig"))
    return buffer.getvalue()


def delete_all(db: Database) -> dict[str, int]:
    """Elimina todos os registos do espaço ativo (o esquema mantém-se). Devolve o número eliminado por tabela."""
    counts: dict[str, int] = {}
    with db.session() as s:
        for table in reversed(Base.metadata.sorted_tables):
            result = s.execute(delete(table))
            counts[table.name] = int(result.rowcount or 0)
    return counts


def table_counts(db: Database) -> dict[str, int]:
    return {model.__tablename__: len(_rows(db, model)) for model in ALL_MODELS}
