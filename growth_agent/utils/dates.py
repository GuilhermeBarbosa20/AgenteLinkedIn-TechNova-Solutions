"""Datas: guardadas em UTC (sem fuso) e apresentadas em Europe/Lisbon, no formato dd/mm/aaaa."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("Europe/Lisbon")

WEEKDAYS_PT = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
MONTHS_PT = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]


def utcnow() -> datetime:
    """Data e hora atuais em UTC, sem informação de fuso (formato usado na base de dados)."""
    return datetime.now(UTC).replace(tzinfo=None)


def today_local() -> date:
    return datetime.now(LOCAL_TZ).date()


def to_local(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC).astimezone(LOCAL_TZ)


def local_date(value: datetime) -> date:
    return to_local(value).date()


def local_midnight_utc(day: date) -> datetime:
    """Meia-noite local de um dia, convertida para UTC sem fuso."""
    local = datetime(day.year, day.month, day.day, tzinfo=LOCAL_TZ)
    return local.astimezone(UTC).replace(tzinfo=None)


def format_date(value: date | datetime | None, empty: str = "—") -> str:
    if value is None:
        return empty
    if isinstance(value, datetime):
        value = local_date(value)
    return value.strftime("%d/%m/%Y")


def format_datetime(value: datetime | None, empty: str = "—") -> str:
    if value is None:
        return empty
    return to_local(value).strftime("%d/%m/%Y %H:%M")


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def month_label(year: int, month: int) -> str:
    return f"{MONTHS_PT[month - 1].capitalize()} de {year}"
